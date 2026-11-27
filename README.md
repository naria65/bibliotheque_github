<p align="center"><img src="icone.png" width="140" alt="Logo Bibliothèque GitHub"></p>

# Bibliothèque GitHub

Une appli de bureau pour **explorer les projets publics de GitHub, classés par domaine, avec une explication simple en français** pour chacun.

- 🔄 Récupère les dépôts les plus étoilés de GitHub, **au-delà de la limite des 1 000** (découpage par tranches d'étoiles)
- 🗂️ Classement automatique en 16 domaines : IA, jeux vidéo, audio/musique, vidéo/design, web, back-end, cloud, sécurité, mobile, outils dev, apprendre, finance, électronique, science/données, systèmes, divers
- 🔞 Catégorie **18+ / sensible** (porno, piratage, triche, malware, IPTV, deepfake…) masquée par défaut, avec un avertissement **avant** d'ouvrir ou de télécharger
- 🇫🇷 Description simple en français pour chaque dépôt, et descriptions rédigées par Claude si tu ajoutes une clé API Anthropic
- ⬇️ Téléchargement d'un dépôt en un clic, ⭐ favoris, recherche, filtres, tri, export CSV, statistiques
- ❓ Tuto interactif au premier lancement : il guide la première analyse, puis chaque bulle glisse jusqu'au bouton qu'elle présente (on peut le désactiver)

## Installation (Mac)

1. Installe **Python depuis [python.org](https://www.python.org/downloads/macos/)**. Le Python fourni par Apple affiche une fenêtre vide.
2. Télécharge `BibliothequeGitHub-Mac.zip` dans la [dernière release](../../releases/latest) et décompresse-le.
3. Dans le Terminal :
   ```bash
   xattr -cr ~/Downloads/BibliothequeGitHub
   bash ~/Downloads/BibliothequeGitHub/CREER_APP_MAC.command
   ```
4. L'appli **Bibliothèque GitHub** est maintenant dans Applications et le Launchpad.

Pas besoin de Xcode ni de PyInstaller : le script fabrique une petite appli `.app` qui lance le programme avec le Python de python.org.

Les données sont dans `~/GitHub-IA` (base `bibliotheque.db`, dépôts téléchargés dans `depots/`).

## Aller plus vite

Sans jeton, GitHub limite à environ 1 000 dépôts par minute, et l'appli fait les pauses toute seule. Un jeton GitHub gratuit (Settings → Developer settings → Personal access tokens, sans aucune permission) rend la récupération environ 3 fois plus rapide. Il se colle dans ⚙️ Réglages.

## Problèmes et améliorations

Tout est expliqué dans [DEPANNAGE-ET-AMELIORATIONS.txt](DEPANNAGE-ET-AMELIORATIONS.txt) : fenêtre vide, appli bloquée par macOS, erreurs de certificats, limites GitHub, réinstallation, et comment faire évoluer l'appli.

## Technique

- Un seul fichier : `bibliotheque_github.py`. Python 3 + Tkinter (Tk 8.6 ou plus), bibliothèque standard uniquement (`certifi` facultatif).
- Les données sont stockées en SQLite.
- La collecte passe par l'API GitHub Search.
- Les descriptions IA sont faites avec l'API Anthropic (facultatif).
- Lancement sans fabriquer l'appli : `python3 bibliotheque_github.py`
