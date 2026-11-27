# -*- coding: utf-8 -*-
"""
Bibliothèque GitHub — application Windows (Python + Tkinter, aucune dépendance externe)

- Récupère les dépôts publics GitHub les plus étoilés (au-delà de la limite de 1 000
  de l'API, en découpant par tranches d'étoiles)
- Les classe par domaine (IA, jeux vidéo, web, audio/musique, sécurité…)
- Signale une catégorie « 18+ / sensible » AVANT que tu cliques
- Donne une description simple en français (automatique, ou rédigée par Claude
  si tu mets une clé API Anthropic dans les Réglages)
- Télécharge un dépôt (ZIP) dans ~/GitHub-IA (Mac) ou D:\\GitHub-IA (Windows)
"""
import json
import os
import re
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import zipfile
import ssl
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

APP_NAME = "Bibliothèque GitHub"
VERSION = "1.5"

# ----------------------------------------------------------------------------
# Emplacements
# ----------------------------------------------------------------------------
DEFAULT_DIR = r"D:\GitHub-IA" if os.name == "nt" and os.path.exists("D:\\") else os.path.join(
    os.path.expanduser("~"), "GitHub-IA")
MAC = sys.platform == "darwin"
POLICE = "Helvetica Neue" if MAC else "Segoe UI"


def _contexte_ssl():
    # Le Python de python.org sur Mac n'a pas toujours les certificats : on utilise certifi s'il est là
    if os.environ.get("SSL_CERT_FILE"):
        return ssl.create_default_context()
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


SSL_CTX = _contexte_ssl()
CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".bibliotheque_github.json")


def load_config():
    cfg = {"dossier": DEFAULT_DIR, "github_token": "", "anthropic_key": "", "objectif": 3000, "tuto_masque": False}
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    except Exception:
        pass
    return cfg


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print("Impossible d'enregistrer la config :", e)


# ----------------------------------------------------------------------------
# Classement par domaine
# ----------------------------------------------------------------------------
# (nom du domaine, explication simple, mots-clés)
DOMAINES = [
    ("🔞 18+ / sensible", "Contenu adulte, illégal ou risqué (piratage, triche, malware, contenu porno…). À ouvrir en connaissance de cause.", []),
    ("🤖 Intelligence artificielle", "Programmes d'IA : chatbots, modèles qui génèrent du texte, des images ou de la voix, apprentissage automatique.",
     ["ai", "llm", "gpt", "machine-learning", "deep-learning", "neural", "pytorch", "tensorflow", "transformer", "chatbot",
      "stable-diffusion", "diffusion", "openai", "langchain", "rag", "agent", "agents", "nlp", "computer-vision", "ml",
      "artificial-intelligence", "ollama", "llama", "whisper", "embedding", "claude", "anthropic", "huggingface", "copilot"]),
    ("🎮 Jeux vidéo", "Jeux, moteurs de jeu, mods, émulateurs et outils pour créer des jeux.",
     ["game", "games", "gamedev", "game-engine", "unity", "unreal", "godot", "minecraft", "roblox", "emulator", "emulation",
      "retro", "nintendo", "steam", "mod", "modding", "fortnite", "pixel-art", "bevy"]),
    ("🎵 Audio / musique", "Son, musique, lecteurs audio, synthétiseurs, traitement de la voix.",
     ["audio", "music", "sound", "midi", "synth", "synthesizer", "dsp", "spotify", "podcast", "voice", "tts", "speech",
      "daw", "vst", "mp3", "player"]),
    ("🎬 Vidéo / image / design", "Montage vidéo, retouche photo, dessin, 3D et outils de création graphique.",
     ["video", "image", "photo", "ffmpeg", "3d", "blender", "graphics", "design", "figma", "svg", "animation", "opencv",
      "camera", "streaming", "youtube", "obs", "icons", "font", "fonts", "ui-design"]),
    ("🌐 Sites web / front-end", "Pour fabriquer des sites et des interfaces web (ce qu'on voit dans le navigateur).",
     ["javascript", "typescript", "react", "vue", "angular", "svelte", "nextjs", "css", "html", "frontend", "web",
      "tailwind", "webpack", "vite", "jquery", "bootstrap", "ui", "components", "browser"]),
    ("🖥️ Serveurs / back-end / bases de données", "La partie « invisible » des applis : serveurs, API, bases de données.",
     ["backend", "api", "server", "database", "sql", "postgres", "postgresql", "mysql", "redis", "mongodb", "graphql",
      "rest", "nodejs", "django", "flask", "fastapi", "spring", "express", "orm", "http"]),
    ("☁️ Cloud / DevOps / infrastructure", "Outils pour installer, faire tourner et surveiller des programmes sur des serveurs.",
     ["docker", "kubernetes", "k8s", "devops", "cloud", "aws", "azure", "gcp", "terraform", "ci", "cd", "ansible",
      "monitoring", "container", "serverless", "self-hosted", "selfhosted", "homelab", "nginx", "linux"]),
    ("🔐 Sécurité / réseau", "Protection, chiffrement, VPN, analyse de réseau et tests de sécurité.",
     ["security", "cybersecurity", "pentest", "pentesting", "encryption", "crypto", "vpn", "network", "networking",
      "firewall", "privacy", "proxy", "dns", "ctf", "osint", "password", "authentication", "oauth"]),
    ("📱 Applis mobiles", "Applications pour téléphone Android ou iPhone.",
     ["android", "ios", "mobile", "flutter", "react-native", "swift", "kotlin", "swiftui", "app"]),
    ("🛠️ Outils pour développeurs", "Éditeurs de code, terminal, utilitaires qui facilitent la vie des programmeurs.",
     ["cli", "terminal", "shell", "vim", "neovim", "vscode", "editor", "git", "productivity", "tool", "tools",
      "developer-tools", "devtools", "linter", "formatter", "debugger", "command-line", "bash", "zsh", "dotfiles"]),
    ("📚 Apprendre / ressources", "Cours, tutoriels, listes de liens (« awesome »), livres et préparation aux entretiens.",
     ["awesome", "awesome-list", "tutorial", "tutorials", "learning", "education", "course", "courses", "book", "books",
      "interview", "roadmap", "cheatsheet", "resources", "free", "list", "guide", "algorithms", "beginner"]),
    ("💰 Finance / crypto-monnaies", "Bourse, blockchain, crypto-monnaies et outils d'argent.",
     ["finance", "trading", "bitcoin", "ethereum", "blockchain", "cryptocurrency", "defi", "web3", "stock", "solidity",
      "wallet", "nft"]),
    ("🔌 Électronique / objets connectés", "Arduino, Raspberry Pi, domotique, robots et matériel électronique.",
     ["arduino", "raspberry-pi", "raspberrypi", "esp32", "iot", "embedded", "hardware", "home-automation",
      "home-assistant", "homeassistant", "robotics", "firmware", "microcontroller", "electronics", "3d-printing"]),
    ("🧪 Science / données", "Analyse de données, statistiques, graphiques et calcul scientifique.",
     ["data-science", "data", "data-analysis", "pandas", "numpy", "jupyter", "statistics", "visualization",
      "scientific-computing", "math", "physics", "biology", "chemistry", "big-data", "spark", "etl"]),
    ("💻 Systèmes / langages", "Langages de programmation, systèmes d'exploitation, compilateurs.",
     ["compiler", "programming-language", "language", "os", "operating-system", "kernel", "rust", "go", "golang",
      "c", "cpp", "interpreter", "runtime", "windows", "macos"]),
    ("📦 Divers", "Dépôt qui ne rentre pas clairement dans une autre catégorie.", []),
]
DOMAINE_NOMS = [d[0] for d in DOMAINES]
DOMAINE_EXPLI = {d[0]: d[1] for d in DOMAINES}
SENSIBLE = DOMAINES[0][0]
DIVERS = DOMAINES[-1][0]

# Mots qui déclenchent la catégorie 18+ / sensible (avec la raison affichée)
MOTS_SENSIBLES = {
    "nsfw": "contenu adulte", "porn": "contenu pornographique", "pornhub": "contenu pornographique",
    "hentai": "contenu adulte", "xxx": "contenu adulte", "onlyfans": "contenu adulte", "nude": "nudité",
    "nudity": "nudité", "erotic": "contenu adulte", "sex": "contenu sexuel", "18+": "contenu adulte",
    "deepnude": "deepfake de nudité", "undress": "deepfake de nudité",
    "crack": "logiciels piratés", "cracked": "logiciels piratés", "keygen": "logiciels piratés",
    "piracy": "piratage", "warez": "piratage", "torrent": "téléchargement P2P (souvent piraté)",
    "iptv": "IPTV (souvent illégal)", "pirate": "piratage",
    "cheat": "triche dans les jeux", "cheats": "triche dans les jeux", "aimbot": "triche dans les jeux",
    "wallhack": "triche dans les jeux", "esp-hack": "triche dans les jeux", "injector": "triche / injection",
    "malware": "logiciel malveillant", "ransomware": "logiciel malveillant", "trojan": "cheval de Troie (ou protocole proxy du même nom)",
    "rat": "contrôle à distance (souvent malveillant)", "keylogger": "espionnage du clavier",
    "stealer": "vol de mots de passe / données", "botnet": "réseau de machines piratées", "ddos": "attaque DDoS",
    "phishing": "hameçonnage", "exploit": "exploitation de failles", "rootkit": "logiciel malveillant",
    "spyware": "logiciel espion", "carding": "fraude bancaire", "darkweb": "dark web", "darknet": "dark web",
    "deepfake": "deepfake", "jailbreak": "contournement de protections", "bypass": "contournement de protections",
    "spam": "spam", "doxing": "doxing", "gambling": "jeux d'argent", "casino": "jeux d'argent",
    "drugs": "drogues", "weapon": "armes",
}

MOTS_AMBIGUS = {"rat", "exploit", "bypass", "jailbreak", "spam", "trojan", "crack", "cracked", "pirate",
                "injector", "sex", "cheat", "cheats", "weapon", "drugs", "deepfake", "torrent", "casino"}

LANG_FR = {"Jupyter Notebook": "Python (carnets Jupyter)", None: "non précisé"}


def _mots(repo):
    texte = " ".join([
        repo.get("name") or "", repo.get("full_name") or "", repo.get("description") or "",
        " ".join(repo.get("topics") or []),
    ]).lower()
    mots = set(re.findall(r"[a-z0-9+#][a-z0-9+#.\-]*", texte))
    # découpe aussi les mots composés : "game-engine" -> "game", "engine"
    for m in list(mots):
        mots.update(p for p in re.split(r"[-_.]", m) if p)
    return mots


def classer(repo):
    """Retourne (domaine principal, autres domaines, raison_sensible ou '')."""
    mots = _mots(repo)
    topics = set(t.lower() for t in (repo.get("topics") or []))

    # Mots ambigus (ex. "trojan" = aussi un protocole réseau, "crack the interview") :
    # ils ne comptent que s'ils sont des mots-clés (topics) explicites du dépôt.
    raisons = sorted({r for m, r in MOTS_SENSIBLES.items()
                      if (m in topics) or (m in mots and m not in MOTS_AMBIGUS)})

    scores = {}
    lang = (repo.get("language") or "").lower()
    for nom, _expli, cles in DOMAINES[1:-1]:
        s = 0
        for c in cles:
            if c in topics:
                s += 3
            elif c in mots:
                s += 1
            if c == lang:
                s += 0.5
        if s:
            scores[nom] = s
    classes = sorted(scores, key=scores.get, reverse=True)
    principal = classes[0] if classes else DIVERS
    autres = classes[1:3]
    if raisons:
        autres = [principal] + autres if principal != DIVERS else autres
        principal = SENSIBLE
    return principal, autres, ", ".join(raisons)


def nombre_fr(n):
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f} M".replace(".", ",")
    if n >= 1000:
        return f"{n/1000:.1f} k".replace(".", ",")
    return str(n)


def description_auto(repo, domaine, raison):
    expli = DOMAINE_EXPLI.get(domaine, "")
    lang = repo.get("language")
    lang = LANG_FR.get(lang, lang)
    parts = []
    if raison:
        parts.append(f"⚠️ Attention : {raison}.")
    parts.append(f"Domaine : {expli}")
    parts.append(f"Écrit principalement en {lang}.")
    parts.append(f"Très suivi : {nombre_fr(repo.get('stargazers_count', 0))} étoiles.")
    return " ".join(parts)


# ----------------------------------------------------------------------------
# Base de données locale
# ----------------------------------------------------------------------------
class Base:
    def __init__(self, dossier):
        os.makedirs(dossier, exist_ok=True)
        self.path = os.path.join(dossier, "bibliotheque.db")
        self.lock = threading.Lock()
        self.cx = sqlite3.connect(self.path, check_same_thread=False)
        self.cx.execute("""CREATE TABLE IF NOT EXISTS depots(
            id INTEGER PRIMARY KEY, full_name TEXT UNIQUE, url TEXT, description TEXT,
            desc_fr TEXT, desc_fr_ia INTEGER DEFAULT 0, langage TEXT, etoiles INTEGER, forks INTEGER,
            topics TEXT, domaine TEXT, autres TEXT, sensible TEXT, licence TEXT,
            maj TEXT, branche TEXT, telecharge TEXT, favori INTEGER DEFAULT 0)""")
        self.cx.commit()

    def ajouter(self, repo):
        domaine, autres, raison = classer(repo)
        lic = (repo.get("license") or {}).get("spdx_id") or ""
        with self.lock:
            ancien = self.cx.execute("SELECT desc_fr, desc_fr_ia FROM depots WHERE full_name=?",
                                     (repo["full_name"],)).fetchone()
            desc_fr = ancien[0] if ancien and ancien[1] else description_auto(repo, domaine, raison)
            ia = ancien[1] if ancien else 0
            self.cx.execute("""INSERT INTO depots(id, full_name, url, description, desc_fr, desc_fr_ia, langage,
                    etoiles, forks, topics, domaine, autres, sensible, licence, maj, branche)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(full_name) DO UPDATE SET description=excluded.description, desc_fr=excluded.desc_fr,
                    langage=excluded.langage, etoiles=excluded.etoiles, forks=excluded.forks, topics=excluded.topics,
                    domaine=excluded.domaine, autres=excluded.autres, sensible=excluded.sensible,
                    licence=excluded.licence, maj=excluded.maj, branche=excluded.branche""",
                            (repo["id"], repo["full_name"], repo["html_url"], repo.get("description") or "",
                             desc_fr, ia, repo.get("language") or "", repo.get("stargazers_count", 0),
                             repo.get("forks_count", 0), ",".join(repo.get("topics") or []), domaine,
                             " | ".join(autres), raison, lic, (repo.get("pushed_at") or "")[:10],
                             repo.get("default_branch") or "main"))

    def commit(self):
        with self.lock:
            self.cx.commit()

    def requete(self, sql, params=()):
        with self.lock:
            return self.cx.execute(sql, params).fetchall()

    def executer(self, sql, params=()):
        with self.lock:
            self.cx.execute(sql, params)
            self.cx.commit()

    def total(self):
        return self.requete("SELECT COUNT(*) FROM depots")[0][0]


# ----------------------------------------------------------------------------
# Accès GitHub
# ----------------------------------------------------------------------------
# Tranches d'étoiles : chaque recherche GitHub est limitée à 1 000 résultats,
# donc on découpe pour aller beaucoup plus loin.
TRANCHES = ["stars:>=100000", "stars:60000..99999", "stars:40000..59999", "stars:30000..39999",
            "stars:25000..29999", "stars:20000..24999", "stars:17000..19999", "stars:15000..16999",
            "stars:13000..14999", "stars:12000..12999", "stars:11000..11999", "stars:10000..10999",
            "stars:9000..9999", "stars:8000..8999", "stars:7500..7999", "stars:7000..7499",
            "stars:6500..6999", "stars:6000..6499", "stars:5600..5999", "stars:5300..5599",
            "stars:5000..5299", "stars:4750..4999", "stars:4500..4749", "stars:4250..4499",
            "stars:4000..4249", "stars:3800..3999", "stars:3600..3799", "stars:3400..3599",
            "stars:3200..3399", "stars:3000..3199", "stars:2850..2999", "stars:2700..2849",
            "stars:2550..2699", "stars:2400..2549", "stars:2300..2399", "stars:2200..2299",
            "stars:2100..2199", "stars:2000..2099"]


def http_json(url, token="", data=None, headers=None, timeout=30):
    h = {"User-Agent": "Bibliotheque-GitHub/" + VERSION, "Accept": "application/vnd.github+json"}
    if token:
        h["Authorization"] = "Bearer " + token
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
        return json.loads(r.read().decode("utf-8")), r.headers


class Collecteur(threading.Thread):
    def __init__(self, base, token, objectif, requete_libre, log, fin):
        super().__init__(daemon=True)
        self.base, self.token, self.objectif = base, token, objectif
        self.requete_libre, self.log, self.fin = requete_libre.strip(), log, fin
        self.stop = False

    def _attendre_quota(self, headers):
        reste = int(headers.get("X-RateLimit-Remaining", "1") or 1)
        if reste <= 0:
            reset = int(headers.get("X-RateLimit-Reset", str(int(time.time()) + 60)))
            attente = max(5, reset - int(time.time()) + 2)
            self.log(f"⏳ Limite GitHub atteinte, pause de {attente} s… (un jeton GitHub dans Réglages accélère)")
            for _ in range(attente):
                if self.stop:
                    return
                time.sleep(1)

    def run(self):
        nouveaux = 0
        try:
            requetes = ([self.requete_libre] if self.requete_libre else []) or TRANCHES
            for q in requetes:
                if self.stop or nouveaux >= self.objectif:
                    break
                for page in range(1, 11):
                    if self.stop or nouveaux >= self.objectif:
                        break
                    url = ("https://api.github.com/search/repositories?" +
                           urllib.parse.urlencode({"q": q, "sort": "stars", "order": "desc",
                                                   "per_page": 100, "page": page}))
                    try:
                        data, headers = http_json(url, self.token)
                    except urllib.error.HTTPError as e:
                        if e.code in (403, 429):
                            self._attendre_quota(e.headers if e.headers.get("X-RateLimit-Remaining") == "0"
                                                 else {"X-RateLimit-Remaining": "0",
                                                       "X-RateLimit-Reset": str(int(time.time()) + 60)})
                            continue
                        if e.code == 422:
                            break
                        raise
                    items = data.get("items", [])
                    for repo in items:
                        self.base.ajouter(repo)
                        nouveaux += 1
                    self.base.commit()
                    self.log(f"✅ {q} — page {page} : +{len(items)} (total base : {self.base.total()})")
                    if len(items) < 100:
                        break
                    self._attendre_quota(headers)
                    time.sleep(0.5 if self.token else 2.2)
            self.log(f"🏁 Terminé : {nouveaux} dépôts récupérés ou mis à jour.")
        except Exception as e:
            self.log(f"❌ Erreur : {e}")
        finally:
            self.fin()


class TraducteurIA(threading.Thread):
    """Rédige des descriptions françaises simples avec Claude (clé API Anthropic)."""
    MODELE = "claude-haiku-5-5"

    def __init__(self, base, cle, limite, log, fin):
        super().__init__(daemon=True)
        self.base, self.cle, self.limite, self.log, self.fin = base, cle, limite, log, fin
        self.stop = False

    def run(self):
        fait = 0
        try:
            while not self.stop and fait < self.limite:
                lot = self.base.requete(
                    "SELECT full_name, description, topics, langage, sensible FROM depots "
                    "WHERE desc_fr_ia=0 ORDER BY etoiles DESC LIMIT 20")
                if not lot:
                    break
                entree = [{"depot": r[0], "description": r[1], "topics": r[2], "langage": r[3],
                           "sensible": r[4]} for r in lot]
                consigne = (
                    "Pour chaque dépôt GitHub ci-dessous, écris en français une description de 1 à 2 phrases "
                    "très simples, compréhensibles par quelqu'un qui n'est pas développeur : à quoi ça sert "
                    "concrètement. Si le dépôt semble adulte, illégal ou risqué, commence par '⚠️ ' et dis "
                    "pourquoi. Réponds UNIQUEMENT avec un objet JSON {\"nom/du-depot\": \"description\"}.\n\n"
                    + json.dumps(entree, ensure_ascii=False))
                corps = json.dumps({"model": self.MODELE, "max_tokens": 4000,
                                    "messages": [{"role": "user", "content": consigne}]}).encode("utf-8")
                rep, _ = http_json("https://api.anthropic.com/v1/messages", data=corps, headers={
                    "x-api-key": self.cle, "anthropic-version": "2023-06-01", "content-type": "application/json",
                    "Accept": "application/json"}, timeout=120)
                texte = "".join(b.get("text", "") for b in rep.get("content", []))
                m = re.search(r"\{.*\}", texte, re.S)
                resultats = json.loads(m.group(0)) if m else {}
                for nom, *_ in lot:
                    d = resultats.get(nom)
                    if d:
                        self.base.executer("UPDATE depots SET desc_fr=?, desc_fr_ia=1 WHERE full_name=?", (d, nom))
                    else:
                        self.base.executer("UPDATE depots SET desc_fr_ia=2 WHERE full_name=?", (nom,))
                fait += len(lot)
                self.log(f"📝 Descriptions IA : {fait} rédigées")
            self.log("🏁 Descriptions IA terminées.")
        except urllib.error.HTTPError as e:
            self.log(f"❌ Erreur API Anthropic {e.code} : {e.read().decode('utf-8', 'ignore')[:200]}")
        except Exception as e:
            self.log(f"❌ Erreur : {e}")
        finally:
            self.fin()


def telecharger_zip(full_name, branche, dossier, token, log):
    nom = full_name.replace("/", "__")
    dest = os.path.join(dossier, "depots", nom)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    url = f"https://codeload.github.com/{full_name}/zip/refs/heads/{branche}"
    zip_path = dest + ".zip"
    log(f"⬇️ Téléchargement de {full_name}…")
    req = urllib.request.Request(url, headers={"User-Agent": "Bibliotheque-GitHub"})
    with urllib.request.urlopen(req, timeout=120, context=SSL_CTX) as r, open(zip_path, "wb") as f:
        while True:
            bloc = r.read(1 << 16)
            if not bloc:
                break
            f.write(bloc)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(dest)
    os.remove(zip_path)
    log(f"✅ {full_name} téléchargé dans {dest}")
    return dest


# ----------------------------------------------------------------------------
# Interface
# ----------------------------------------------------------------------------
class App(tk.Tk):
    COLS = [("full_name", "Dépôt", 230), ("domaine", "Domaine", 210), ("etoiles", "⭐", 70),
            ("langage", "Langage", 100), ("maj", "Mis à jour", 85), ("telecharge", "Sur le disque", 90)]

    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self.title(f"{APP_NAME} {VERSION}")
        self.geometry("1250x760")
        self._mettre_icone()
        self.minsize(950, 600)
        self.base = Base(self.cfg["dossier"])
        self.tache = None
        self._construire()
        self.rafraichir()
        if not self.cfg.get("tuto_masque"):
            self.after(400, self.tuto)

    def _mettre_icone(self):
        """Logo dans le Dock (Mac) / la barre des tâches (Windows) et sur les fenêtres."""
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        for chemin in (os.path.join(base, "icone.png"), os.path.join(base, "..", "Resources", "icone.png")):
            if os.path.exists(chemin):
                try:
                    self._icone = tk.PhotoImage(file=chemin)
                    # Tk 8.6+ lit le PNG ; on réduit pour la barre de titre
                    petite = self._icone.subsample(max(1, self._icone.width() // 256))
                    self._icone_petite = petite
                    self.iconphoto(True, self._icone, petite)
                except Exception as e:
                    print("Icône non chargée :", e, file=sys.stderr)
                break

    # -- construction --------------------------------------------------------
    def _construire(self):
        style = ttk.Style(self)
        try:
            style.theme_use("vista" if os.name == "nt" else ("aqua" if MAC else "clam"))
        except tk.TclError:
            pass
        style.configure("Treeview", rowheight=24)
        style.configure("Sensible.Treeview", foreground="#b00020")

        barre = ttk.Frame(self, padding=6)
        barre.pack(fill="x")
        ttk.Label(barre, text="Rechercher :").pack(side="left")
        self.v_recherche = tk.StringVar()
        e = self.e_recherche = ttk.Entry(barre, textvariable=self.v_recherche, width=32)
        e.pack(side="left", padx=4)
        e.bind("<KeyRelease>", lambda _e: self._planifier_rafraichir())

        ttk.Label(barre, text="Domaine :").pack(side="left", padx=(10, 0))
        self.v_domaine = tk.StringVar(value="Tous")
        cb = self.cb_domaine = ttk.Combobox(barre, textvariable=self.v_domaine, state="readonly", width=34,
                          values=["Tous"] + DOMAINE_NOMS)
        cb.pack(side="left", padx=4)
        cb.bind("<<ComboboxSelected>>", lambda _e: self.rafraichir())

        self.v_masquer = tk.BooleanVar(value=True)
        self.c_masquer = ttk.Checkbutton(barre, text="Masquer le 18+ / sensible", variable=self.v_masquer,
                                         command=self.rafraichir)
        self.c_masquer.pack(side="left", padx=8)
        self.v_favoris = tk.BooleanVar(value=False)
        self.c_favoris = ttk.Checkbutton(barre, text="Favoris seulement", variable=self.v_favoris,
                                         command=self.rafraichir)
        self.c_favoris.pack(side="left")
        self.v_dl = tk.BooleanVar(value=False)
        self.c_dl = ttk.Checkbutton(barre, text="Téléchargés seulement", variable=self.v_dl,
                                    command=self.rafraichir)
        self.c_dl.pack(side="left", padx=8)

        barre2 = ttk.Frame(self, padding=(6, 0, 6, 6))
        barre2.pack(fill="x")
        self.b_collecte = ttk.Button(barre2, text="🔄 Agrandir la bibliothèque", command=self.lancer_collecte)
        self.b_collecte.pack(side="left")
        self.b_ia = ttk.Button(barre2, text="📝 Descriptions FR par IA", command=self.lancer_ia)
        self.b_ia.pack(side="left", padx=4)
        self.b_stop = ttk.Button(barre2, text="⏹ Arrêter", command=self.arreter, state="disabled")
        self.b_stop.pack(side="left")
        ttk.Button(barre2, text="📁 Ouvrir le dossier GitHub-IA", command=self.ouvrir_dossier).pack(side="left", padx=4)
        self.b_export = ttk.Button(barre2, text="📤 Exporter (CSV)", command=self.exporter)
        self.b_export.pack(side="left")
        self.b_tuto = ttk.Button(barre2, text="❓ Tuto", command=self.tuto)
        self.b_tuto.pack(side="right", padx=(4, 0))
        self.b_reglages = ttk.Button(barre2, text="⚙️ Réglages", command=self.reglages)
        self.b_reglages.pack(side="right")
        self.b_stats = ttk.Button(barre2, text="📊 Statistiques", command=self.stats)
        self.b_stats.pack(side="right", padx=4)

        pan = ttk.PanedWindow(self, orient="horizontal")
        pan.pack(fill="both", expand=True, padx=6)

        gauche = ttk.Frame(pan)
        self.arbre = ttk.Treeview(gauche, columns=[c[0] for c in self.COLS], show="headings", selectmode="browse")
        for cle, titre, larg in self.COLS:
            self.arbre.heading(cle, text=titre, command=lambda c=cle: self.trier(c))
            self.arbre.column(cle, width=larg, anchor="e" if cle == "etoiles" else "w")
        self.arbre.tag_configure("sensible", foreground="#b00020")
        self.arbre.tag_configure("dl", background="#e8f5e9")
        sb = ttk.Scrollbar(gauche, orient="vertical", command=self.arbre.yview)
        self.arbre.configure(yscrollcommand=sb.set)
        self.arbre.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.arbre.bind("<<TreeviewSelect>>", lambda _e: self.afficher_detail())
        self.arbre.bind("<Double-1>", lambda _e: self.ouvrir_github())
        pan.add(gauche, weight=3)

        droite = ttk.Frame(pan, padding=8)
        self.t_titre = ttk.Label(droite, text="", font=(POLICE, 13, "bold"), wraplength=420)
        self.t_titre.pack(anchor="w")
        self.t_alerte = tk.Label(droite, text="", fg="white", bg="#b00020", font=(POLICE, 10, "bold"),
                                 wraplength=420, justify="left")
        self.detail = tk.Text(droite, wrap="word", height=20, width=50, relief="flat",
                              font=(POLICE, 10), bg=self.cget("bg"))
        self.detail.pack(fill="both", expand=True, pady=6)
        boutons = self.f_boutons = ttk.Frame(droite)
        boutons.pack(fill="x")
        ttk.Button(boutons, text="🌐 Ouvrir sur GitHub", command=self.ouvrir_github).pack(side="left")
        ttk.Button(boutons, text="⬇️ Télécharger", command=self.telecharger).pack(side="left", padx=4)
        ttk.Button(boutons, text="⭐ Favori", command=self.basculer_favori).pack(side="left")
        ttk.Button(boutons, text="📂 Ouvrir le dossier", command=self.ouvrir_dossier_depot).pack(side="left", padx=4)
        pan.add(droite, weight=2)

        bas = ttk.Frame(self, padding=6)
        bas.pack(fill="x")
        self.v_statut = tk.StringVar()
        ttk.Label(bas, textvariable=self.v_statut).pack(side="left")
        self.journal = tk.Text(self, height=5, font=("Consolas", 9), state="disabled")
        self.journal.pack(fill="x", padx=6, pady=(0, 6))
        self.f_droite = droite

        self.tri = ("etoiles", True)
        self._timer = None

    # -- liste ---------------------------------------------------------------
    def _planifier_rafraichir(self):
        if self._timer:
            self.after_cancel(self._timer)
        self._timer = self.after(250, self.rafraichir)

    def trier(self, col):
        self.tri = (col, not self.tri[1] if self.tri[0] == col else col == "etoiles")
        self.rafraichir()

    def rafraichir(self):
        where, p = [], []
        q = self.v_recherche.get().strip()
        if q:
            where.append("(full_name LIKE ? OR description LIKE ? OR desc_fr LIKE ? OR topics LIKE ?)")
            p += [f"%{q}%"] * 4
        d = self.v_domaine.get()
        if d != "Tous":
            where.append("(domaine=? OR autres LIKE ?)")
            p += [d, f"%{d}%"]
        if self.v_masquer.get() and d != SENSIBLE:
            where.append("domaine<>?")
            p.append(SENSIBLE)
        if self.v_favoris.get():
            where.append("favori=1")
        if self.v_dl.get():
            where.append("telecharge IS NOT NULL AND telecharge<>''")
        col, desc = self.tri
        sql = ("SELECT full_name, domaine, etoiles, langage, maj, telecharge FROM depots" +
               (" WHERE " + " AND ".join(where) if where else "") +
               f" ORDER BY {col} {'DESC' if desc else 'ASC'} LIMIT 5000")
        lignes = self.base.requete(sql, p)
        self.arbre.delete(*self.arbre.get_children())
        for nom, dom, et, lang, maj, dl in lignes:
            tags = []
            if dom == SENSIBLE:
                tags.append("sensible")
            if dl:
                tags.append("dl")
            self.arbre.insert("", "end", iid=nom, values=(nom, dom, f"{et:,}".replace(",", " "), lang, maj,
                                                          "✔" if dl else ""), tags=tags)
        total = self.base.total()
        self.v_statut.set(f"{len(lignes)} affichés sur {total} dépôts dans la bibliothèque — base : {self.base.path}")
        if total == 0:
            self.log("👋 Bibliothèque vide : clique sur « Agrandir la bibliothèque » pour la remplir.")

    def selection(self):
        s = self.arbre.selection()
        return s[0] if s else None

    def afficher_detail(self):
        nom = self.selection()
        if not nom:
            return
        r = self.base.requete("SELECT * FROM depots WHERE full_name=?", (nom,))
        if not r:
            return
        cols = [c[1] for c in self.base.requete("PRAGMA table_info(depots)")]
        d = dict(zip(cols, r[0]))
        self.t_titre.config(text=("⭐ " if d["favori"] else "") + d["full_name"])
        if d["sensible"]:
            self.t_alerte.config(text=f"🔞 SENSIBLE — {d['sensible']}")
            self.t_alerte.pack(anchor="w", fill="x", pady=(4, 0), before=self.detail)
        else:
            self.t_alerte.pack_forget()
        txt = [
            "EN FRANÇAIS, SIMPLEMENT :", d["desc_fr"] or "—", "",
            "Description d'origine (anglais) :", d["description"] or "—", "",
            f"Domaine : {d['domaine']}",
            f"Aussi : {d['autres'] or '—'}",
            f"Étoiles : {d['etoiles']:,}".replace(",", " ") + f"   •   Forks : {d['forks']:,}".replace(",", " "),
            f"Langage : {d['langage'] or '—'}   •   Licence : {d['licence'] or '—'}",
            f"Dernière mise à jour : {d['maj']}",
            f"Mots-clés : {d['topics'] or '—'}",
            f"Sur ton disque : {d['telecharge'] or 'non'}",
        ]
        self.detail.config(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", "\n".join(txt))
        self.detail.config(state="disabled")

    # -- actions -------------------------------------------------------------
    def log(self, msg):
        def _f():
            self.journal.config(state="normal")
            self.journal.insert("end", time.strftime("%H:%M:%S ") + msg + "\n")
            self.journal.see("end")
            self.journal.config(state="disabled")
        self.after(0, _f)

    def _occupe(self, oui):
        self.b_collecte.config(state="disabled" if oui else "normal")
        self.b_ia.config(state="disabled" if oui else "normal")
        self.b_stop.config(state="normal" if oui else "disabled")

    def _fin_tache(self):
        def _f():
            self.tache = None
            self._occupe(False)
            self.rafraichir()
        self.after(0, _f)

    def lancer_collecte(self):
        fen = tk.Toplevel(self)
        fen.title("Agrandir la bibliothèque")
        fen.transient(self)
        fen.grab_set()
        ttk.Label(fen, text="Combien de dépôts récupérer (les plus étoilés d'abord) ?").pack(padx=12, pady=(12, 2), anchor="w")
        premiere = self.base.total() == 0
        v_nb = tk.IntVar(value=1000 if premiere else self.cfg.get("objectif", 3000))
        ttk.Spinbox(fen, from_=100, to=40000, increment=500, textvariable=v_nb, width=10).pack(padx=12, anchor="w")
        ttk.Label(fen, text="Ou une recherche GitHub précise (facultatif), ex. : topic:minecraft stars:>200").pack(
            padx=12, pady=(10, 2), anchor="w")
        v_q = tk.StringVar()
        ttk.Entry(fen, textvariable=v_q, width=55).pack(padx=12, anchor="w")
        ttk.Label(fen, foreground="#666", text=("Sans jeton GitHub : ~1 000 dépôts toutes les 1-2 min.\n"
                                                "Avec un jeton (Réglages) : nettement plus rapide.")).pack(padx=12, pady=8, anchor="w")

        def go():
            nb = max(100, int(v_nb.get()))
            self.cfg["objectif"] = nb
            save_config(self.cfg)
            fen.destroy()
            self._occupe(True)
            self.tache = Collecteur(self.base, self.cfg["github_token"], nb, v_q.get(), self.log, self._fin_tache)
            self.tache.start()
            self.log("🚀 Récupération lancée…")
        ttk.Button(fen, text="Lancer", command=go).pack(pady=(0, 12))
        tuto = getattr(self, "_tuto_actif", None)
        if tuto:  # la bulle du tuto ne doit pas cacher cette fenêtre
            tuto["cacher"]()
            fen.bind("<Destroy>", lambda e: e.widget is fen and self.after(200, tuto["reafficher"]))

    def lancer_ia(self):
        if not self.cfg.get("anthropic_key"):
            messagebox.showinfo(APP_NAME, "Pour des descriptions rédigées par Claude, mets ta clé API Anthropic "
                                          "dans ⚙️ Réglages.\n\nSans clé, l'appli donne déjà une description "
                                          "automatique simple pour chaque dépôt.")
            return
        reste = self.base.requete("SELECT COUNT(*) FROM depots WHERE desc_fr_ia=0")[0][0]
        if not messagebox.askyesno(APP_NAME, f"{reste} dépôts sans description IA.\nEn rédiger jusqu'à 500 "
                                             f"maintenant (les plus étoilés d'abord) ?\n\nCela utilise ta clé API "
                                             f"(coût faible, quelques centimes)."):
            return
        self._occupe(True)
        self.tache = TraducteurIA(self.base, self.cfg["anthropic_key"], 500, self.log, self._fin_tache)
        self.tache.start()

    def arreter(self):
        if self.tache:
            self.tache.stop = True
            self.log("⏹ Arrêt demandé…")

    def ouvrir_github(self):
        nom = self.selection()
        if not nom:
            return
        r = self.base.requete("SELECT domaine, sensible FROM depots WHERE full_name=?", (nom,))
        if r and r[0][0] == SENSIBLE:
            if not messagebox.askyesno("🔞 Contenu sensible",
                                       f"{nom} est classé 18+ / sensible :\n{r[0][1]}\n\nOuvrir quand même ?"):
                return
        webbrowser.open(f"https://github.com/{nom}")

    def telecharger(self):
        nom = self.selection()
        if not nom:
            return
        dom, raison, branche = self.base.requete("SELECT domaine, sensible, branche FROM depots WHERE full_name=?",
                                                  (nom,))[0]
        if dom == SENSIBLE and not messagebox.askyesno(
                "🔞 Contenu sensible", f"{nom} est classé sensible ({raison}).\n"
                                      f"Ces dépôts peuvent contenir des virus. Télécharger quand même ?"):
            return

        def job():
            try:
                dest = telecharger_zip(nom, branche or "main", self.cfg["dossier"], self.cfg["github_token"], self.log)
                self.base.executer("UPDATE depots SET telecharge=? WHERE full_name=?", (dest, nom))
                self.after(0, self.rafraichir)
            except Exception as e:
                self.log(f"❌ Téléchargement impossible ({nom}) : {e}")
        threading.Thread(target=job, daemon=True).start()

    def basculer_favori(self):
        nom = self.selection()
        if nom:
            self.base.executer("UPDATE depots SET favori=1-favori WHERE full_name=?", (nom,))
            self.afficher_detail()

    def _ouvrir(self, chemin):
        if not os.path.exists(chemin):
            messagebox.showwarning(APP_NAME, f"Dossier introuvable :\n{chemin}")
            return
        if os.name == "nt":
            os.startfile(chemin)
        elif MAC:
            subprocess.run(["open", chemin])
        else:
            subprocess.run(["xdg-open", chemin])

    def ouvrir_dossier(self):
        self._ouvrir(self.cfg["dossier"])

    def ouvrir_dossier_depot(self):
        nom = self.selection()
        if nom:
            r = self.base.requete("SELECT telecharge FROM depots WHERE full_name=?", (nom,))
            if r and r[0][0]:
                self._ouvrir(r[0][0])
            else:
                messagebox.showinfo(APP_NAME, "Ce dépôt n'est pas encore téléchargé.")

    def exporter(self):
        chemin = filedialog.asksaveasfilename(defaultextension=".csv", initialdir=self.cfg["dossier"],
                                              initialfile="bibliotheque_github.csv", filetypes=[("CSV", "*.csv")])
        if not chemin:
            return
        import csv
        lignes = self.base.requete("SELECT full_name, url, domaine, autres, sensible, etoiles, langage, desc_fr, "
                                   "description, topics, maj FROM depots ORDER BY etoiles DESC")
        with open(chemin, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["Dépôt", "Lien", "Domaine", "Autres domaines", "Sensible", "Étoiles", "Langage",
                        "Description FR", "Description d'origine", "Mots-clés", "Mis à jour"])
            w.writerows(lignes)
        self.log(f"📤 Exporté : {chemin}")

    def stats(self):
        lignes = self.base.requete("SELECT domaine, COUNT(*) FROM depots GROUP BY domaine ORDER BY 2 DESC")
        total = sum(n for _, n in lignes) or 1
        txt = "\n".join(f"{d} : {n}  ({100*n/total:.0f} %)" for d, n in lignes)
        messagebox.showinfo("Statistiques", f"{total} dépôts\n\n{txt}")

    # (titre, texte, éléments à montrer — attributs de App ; vide = centré)
    TUTO = [
        ("👋 Bienvenue !",
         "La Bibliothèque GitHub range les projets publics de GitHub par domaine, avec une "
         "explication simple en français pour chacun.\n\nOn commence par remplir ta bibliothèque, "
         "puis ce tuto te montre chaque bouton, directement à côté de lui (encadré en orange).", []),
        ("Première analyse",
         "Pour commencer, clique sur ce bouton puis sur « Lancer ».\n\n"
         "• Le nombre proposé (1 000) suffit pour démarrer : les dépôts les plus populaires arrivent en premier.\n"
         "• Plus tard, tu pourras en récupérer beaucoup plus, ou faire une recherche précise "
         "(ex. topic:minecraft stars:>200).\n\n"
         "Le tuto continue dès que les premiers dépôts sont arrivés ; la récupération se poursuit en arrière-plan.",
         ["b_collecte"], "analyse"),
        ("Rechercher",
         "Tape un mot (ex. musique, minecraft, montage) : ça cherche dans les noms, "
         "les descriptions et les mots-clés, au fur et à mesure.", ["e_recherche"]),
        ("Choisir un domaine",
         "N'affiche qu'une catégorie : IA, jeux vidéo, audio/musique, électronique, sécurité…", ["cb_domaine"]),
        ("🔞 Contenu sensible",
         "Les dépôts adultes, illégaux ou risqués (porno, piratage, triche, virus, IPTV, deepfake…) "
         "sont CACHÉS tant que cette case est cochée.\n\n"
         "Décoche-la pour les voir : ils sont écrits en rouge, et l'appli te prévient AVANT de les ouvrir "
         "ou de les télécharger. Le classement est automatique et peut se tromper.", ["c_masquer"]),
        ("Favoris et téléchargés",
         "Ces cases n'affichent que tes favoris ⭐, ou que les dépôts déjà copiés sur ton Mac.",
         ["c_favoris", "c_dl"]),
        ("La liste",
         "Tous les dépôts. Clique sur un titre de colonne pour trier (étoiles = popularité, langage, date…).\n"
         "Double-clic sur une ligne : ouvre le projet sur GitHub. Les lignes vertes sont téléchargées.",
         ["arbre"], "selection"),
        ("Comprendre un dépôt",
         "Clique sur une ligne : ici s'affiche « EN FRANÇAIS, SIMPLEMENT » (à quoi sert le projet), "
         "puis la description d'origine, le domaine, les étoiles, le langage…\n\n"
         "(Le tuto a sélectionné le premier dépôt de la liste pour te montrer.)", ["detail"], "selection"),
        ("Ouvrir, télécharger, garder",
         "• 🌐 ouvre la page du projet\n• ⬇️ copie le projet dans GitHub-IA/depots\n"
         "• ⭐ ajoute/retire des favoris\n• 📂 ouvre le dossier du projet téléchargé\n\n"
         "Ils agissent sur le dépôt sélectionné dans la liste.", ["f_boutons"], "selection"),
        ("Descriptions par IA",
         "Avec une clé API Anthropic (dans ⚙️ Réglages), ce bouton fait rédiger par Claude de vraies "
         "explications claires en français (quelques centimes pour des centaines de dépôts).", ["b_ia"]),
        ("Exporter et statistiques",
         "📤 enregistre toute la liste dans un tableau (Numbers, Excel).\n"
         "📊 montre combien de dépôts il y a par domaine.", ["b_export", "b_stats"]),
        ("Réglages",
         "Ton dossier, et tes clés. Astuce : un jeton GitHub gratuit (github.com → Settings → Developer "
         "settings → Personal access tokens, aucune case à cocher) rend la récupération 3× plus rapide.",
         ["b_reglages"]),
        ("C'est tout !",
         "Tu peux revoir ce tuto à tout moment avec ce bouton.\n\nBonne exploration 🚀", ["b_tuto"]),
    ]

    def _surligner(self, cibles, detruire=False):
        """Cadre orange (4 fines fenêtres, créées une seule fois puis déplacées) autour
        des éléments ; renvoie leur rectangle écran, ou None."""
        cadres = getattr(self, "_cadres_tuto", [])
        if detruire:
            for w in cadres:
                w.destroy()
            self._cadres_tuto = []
            return None
        widgets = [getattr(self, c, None) for c in cibles]
        widgets = [w for w in widgets if w is not None and w.winfo_ismapped()]
        if not widgets:
            for w in cadres:
                w.withdraw()
            return None
        if not cadres:
            for _ in range(4):
                b = tk.Toplevel(self)
                b.withdraw()
                b.overrideredirect(True)
                b.configure(bg="#ff8c00")
                try:
                    b.attributes("-topmost", True)
                except tk.TclError:
                    pass
                cadres.append(b)
            self._cadres_tuto = cadres
        x1 = min(w.winfo_rootx() for w in widgets) - 4
        y1 = min(w.winfo_rooty() for w in widgets) - 4
        x2 = max(w.winfo_rootx() + w.winfo_width() for w in widgets) + 4
        y2 = max(w.winfo_rooty() + w.winfo_height() for w in widgets) + 4
        e = 3
        for b, (x, y, l, h) in zip(cadres, [(x1, y1, x2 - x1, e), (x1, y2 - e, x2 - x1, e),
                                             (x1, y1, e, y2 - y1), (x2 - e, y1, e, y2 - y1)]):
            b.geometry(f"{max(1, l)}x{max(1, h)}+{x}+{y}")
            if b.state() == "withdrawn":
                b.deiconify()
        return (x1, y1, x2, y2)

    def tuto(self):
        if getattr(self, "_fen_tuto", None) and self._fen_tuto.winfo_exists():
            self._fen_tuto.lift()
            return
        fen = tk.Toplevel(self)
        fen.withdraw()
        self._fen_tuto = fen
        fen.title("Tuto — " + APP_NAME)
        fen.transient(self)
        fen.resizable(False, False)
        fleche_haut = ttk.Label(fen, font=(POLICE, 18), foreground="#ff8c00")
        cadre = ttk.Frame(fen, padding=(16, 8, 16, 14))
        fleche_bas = ttk.Label(fen, font=(POLICE, 18), foreground="#ff8c00")
        cadre.pack(fill="both", expand=True)
        titre = ttk.Label(cadre, font=(POLICE, 15, "bold"))
        titre.pack(anchor="w")
        texte = ttk.Label(cadre, font=(POLICE, 12), wraplength=400, justify="left")
        texte.pack(anchor="w", pady=(8, 10), fill="x")
        attente = ttk.Label(cadre, font=(POLICE, 12, "bold"), foreground="#d46b00",
                            wraplength=400, justify="left")
        points = ttk.Label(cadre, font=(POLICE, 10))
        points.pack()
        v_masquer = tk.BooleanVar(value=bool(self.cfg.get("tuto_masque")))
        bas = ttk.Frame(cadre)
        bas.pack(fill="x", pady=(10, 0))
        ttk.Checkbutton(bas, text="Ne plus afficher au démarrage", variable=v_masquer).pack(side="left")
        b_suiv = ttk.Button(bas, text="Suivant ▶")
        b_suiv.pack(side="right")
        b_prec = ttk.Button(bas, text="◀")
        b_prec.pack(side="right", padx=4)
        etat = {"i": 0}

        def fermer():
            self.cfg["tuto_masque"] = bool(v_masquer.get())
            save_config(self.cfg)
            if etat.get("anim"):
                self.after_cancel(etat["anim"])
            if etat.get("sonde"):
                self.after_cancel(etat["sonde"])
            self._tuto_actif = None
            self._surligner([], detruire=True)
            try:
                self.unbind("<Configure>", etat.get("lien"))
            except Exception:
                pass
            fen.destroy()

        def deplacer(x, y, anime):
            """Fait glisser la bulle jusqu'à (x, y) en ~160 ms, sans la cacher."""
            if etat.get("anim"):
                self.after_cancel(etat["anim"])
                etat["anim"] = None
            if fen.state() == "withdrawn":  # première apparition : directement à sa place
                fen.geometry(f"+{x}+{y}")
                fen.deiconify()
                fen.lift()
                fen.focus_force()
                return
            def pos():  # position demandée (comme dans fen.geometry), pas celle du contenu
                m = re.search(r"([+-]-?\d+)([+-]-?\d+)$", fen.geometry())
                return tuple(int(v.lstrip("+")) for v in m.groups())
            x0, y0 = pos()
            if not anime or (abs(x - x0) < 3 and abs(y - y0) < 3):
                fen.geometry(f"+{x}+{y}")
                return
            n = 10

            def pas(k=1):
                t = k / n
                t = 1 - (1 - t) ** 3  # ralentit à l'arrivée
                fen.geometry(f"+{round(x0 + (x - x0) * t)}+{round(y0 + (y - y0) * t)}")
                if k < n:
                    etat["anim"] = self.after(16, lambda: pas(k + 1))
                else:
                    etat["anim"] = None
                    if pos() != (x, y) and not MAC:
                        # certains gestionnaires de fenêtres (Linux) ignorent le déplacement
                        fen.withdraw()
                        fen.geometry(f"+{x}+{y}")
                        fen.deiconify()
            pas()

        def placer(anime=True):
            i = etat["i"]
            self.update_idletasks()
            rect = self._surligner(self.TUTO[i][2])
            fleche_haut.pack_forget()
            fleche_bas.pack_forget()
            fen.update_idletasks()
            fw, fh = fen.winfo_reqwidth(), fen.winfo_reqheight() + 30
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
            if rect is None:  # centré sur la fenêtre principale
                x = self.winfo_rootx() + (self.winfo_width() - fw) // 2
                y = self.winfo_rooty() + (self.winfo_height() - fh) // 3
            else:
                x1, y1, x2, y2 = rect
                cx = (x1 + x2) // 2
                x = cx - fw // 2
                grand = (y2 - y1) > 250
                if grand and x1 - 10 - fw >= 0:  # grande zone : à gauche
                    x, y = x1 - 10 - fw, (y1 + y2) // 2 - fh // 2
                elif grand and x2 + 10 + fw <= sw:  # grande zone : à droite
                    x, y = x2 + 10, (y1 + y2) // 2 - fh // 2
                elif y2 + 10 + fh < sh - 40:  # en dessous de l'élément
                    y = y2 + 10
                    fleche_haut.pack(before=cadre, anchor="w")
                elif y1 - 10 - fh > 30:  # au-dessus
                    y = y1 - 10 - fh
                    fleche_bas.pack(after=cadre, anchor="w")
                elif x2 + 10 + fw < sw:  # à droite
                    x, y = x2 + 10, max(30, (y1 + y2) // 2 - fh // 2)
                else:  # à gauche (ex. grande zone qui occupe la hauteur)
                    x, y = max(0, x1 - 10 - fw), max(30, (y1 + y2) // 2 - fh // 2)
                fen.update_idletasks()
                # la flèche pointe vers le centre de l'élément
                decal = max(8, min(fw - 30, cx - max(0, min(x, sw - fw)) - 10))
                fleche_haut.config(text="▲", padding=(decal, 0, 0, 0))
                fleche_bas.config(text="▼", padding=(decal, 0, 0, 0))
            x = max(0, min(x, sw - fw))
            y = max(25, min(y, sh - fh - 10))
            deplacer(x, y, anime)

        def option(i):
            return self.TUTO[i][3] if len(self.TUTO[i]) > 3 else None

        def selectionner_un_depot():
            if not self.arbre.selection():
                enfants = self.arbre.get_children()
                if enfants:
                    self.arbre.selection_set(enfants[0])
                    self.arbre.see(enfants[0])
                    self.afficher_detail()

        def sonder():
            """Étape « Première analyse » : attend que des dépôts soient arrivés."""
            etat["sonde"] = None
            if not fen.winfo_exists() or option(etat["i"]) != "analyse":
                return
            total = self.base.total()
            avant = attente.cget("text")
            if total > 0:
                if total != etat.get("dernier_total"):
                    etat["dernier_total"] = total
                    self.rafraichir()
                encours = self.tache is not None
                attente.config(text=f"✅ {total} dépôts récupérés" +
                               (" (ça continue en arrière-plan)" if encours else "") +
                               " : clique sur « Suivant ▶ ».")
                b_suiv.config(state="normal")
            else:
                attente.config(text="⏳ Récupération en cours… les premiers dépôts arrivent." if self.tache
                               else "👉 Clique sur « Agrandir la bibliothèque » (encadré) pour continuer.")
                b_suiv.config(state="disabled")
            if attente.cget("text") != avant and fen.state() != "withdrawn":
                placer(False)  # la bulle a changé de taille
            etat["sonde"] = self.after(700, sonder)

        def montrer():
            i = etat["i"]
            t, corps = self.TUTO[i][0], self.TUTO[i][1]
            titre.config(text=t)
            texte.config(text=corps)
            points.config(text=f"{i + 1} / {len(self.TUTO)}   " +
                          " ".join("●" if k == i else "○" for k in range(len(self.TUTO))))
            b_prec.config(state="normal" if i > 0 else "disabled")
            b_suiv.config(text="Terminer ✔" if i == len(self.TUTO) - 1 else "Suivant ▶", state="normal")
            if etat.get("sonde"):
                self.after_cancel(etat["sonde"])
                etat["sonde"] = None
            if option(i) == "analyse":
                attente.pack(before=points, anchor="w", pady=(0, 8))
                attente.config(text="")
                sonder()
            else:
                attente.pack_forget()
            if option(i) == "selection":
                selectionner_un_depot()
            placer()

        def suivant():
            if str(b_suiv.cget("state")) == "disabled":
                return
            if etat["i"] == len(self.TUTO) - 1:
                fermer()
            else:
                etat["i"] += 1
                montrer()

        def precedent():
            etat["i"] = max(0, etat["i"] - 1)
            montrer()

        def fenetre_bougee(ev):
            if ev.widget is self and fen.winfo_exists():
                if etat.get("attente"):
                    self.after_cancel(etat["attente"])
                etat["attente"] = self.after(150, lambda: placer(False))

        b_suiv.config(command=suivant)
        b_prec.config(command=precedent)
        fen.protocol("WM_DELETE_WINDOW", fermer)
        fen.bind("<Right>", lambda _e: suivant())
        fen.bind("<Left>", lambda _e: precedent())
        fen.bind("<Escape>", lambda _e: fermer())
        etat["lien"] = self.bind("<Configure>", fenetre_bougee, add="+")

        def cacher():
            fen.withdraw()
            for c in getattr(self, "_cadres_tuto", []):
                c.withdraw()

        def reafficher():
            if fen.winfo_exists():
                placer(False)

        self._tuto_actif = {"cacher": cacher, "reafficher": reafficher}
        montrer()

    def reglages(self):
        fen = tk.Toplevel(self)
        fen.title("Réglages")
        fen.transient(self)
        fen.grab_set()
        champs = {}
        for cle, titre, aide in [
            ("dossier", "Dossier de la bibliothèque", "Où sont stockés la base et les dépôts téléchargés."),
            ("github_token", "Jeton GitHub (facultatif)", "github.com → Settings → Developer settings → "
                                                           "Personal access tokens (aucun droit nécessaire)."),
            ("anthropic_key", "Clé API Anthropic (facultatif)", "console.anthropic.com → API Keys. "
                                                                "Sert aux descriptions FR rédigées par Claude."),
        ]:
            ttk.Label(fen, text=titre, font=(POLICE, 10, "bold")).pack(padx=12, pady=(10, 0), anchor="w")
            v = tk.StringVar(value=self.cfg.get(cle, ""))
            ligne = ttk.Frame(fen)
            ligne.pack(padx=12, fill="x")
            ttk.Entry(ligne, textvariable=v, width=60, show="" if cle == "dossier" else "•").pack(side="left")
            if cle == "dossier":
                ttk.Button(ligne, text="…", width=3,
                           command=lambda v=v: v.set(filedialog.askdirectory(initialdir=v.get()) or v.get())
                           ).pack(side="left", padx=4)
            ttk.Label(fen, text=aide, foreground="#666").pack(padx=12, anchor="w")
            champs[cle] = v

        def ok():
            ancien = self.cfg["dossier"]
            for k, v in champs.items():
                self.cfg[k] = v.get().strip()
            save_config(self.cfg)
            if self.cfg["dossier"] != ancien:
                self.base = Base(self.cfg["dossier"])
                self.rafraichir()
            fen.destroy()
            self.log("⚙️ Réglages enregistrés.")
        ttk.Button(fen, text="Enregistrer", command=ok).pack(pady=12)


if __name__ == "__main__":
    if "--test" in sys.argv:  # petit test sans interface
        b = Base(os.path.join(os.path.expanduser("~"), "GitHub-IA-test"))
        c = Collecteur(b, "", 200, "", print, lambda: None)
        c.run()
        for row in b.requete("SELECT domaine, COUNT(*) FROM depots GROUP BY domaine ORDER BY 2 DESC"):
            print(row)
        sys.exit()
    App().mainloop()
