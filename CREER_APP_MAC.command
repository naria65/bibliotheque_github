#!/bin/bash
# Fabrique "Bibliothèque GitHub.app" SANS PyInstaller ni Xcode :
# une petite appli Mac qui lance le programme avec le Python installé.
cd "$(dirname "$0")" || exit 1
echo ""
echo "=== Création de l'application Mac Bibliothèque GitHub ==="
echo ""

# 1. Trouver un Python qui a Tkinter (de préférence celui de python.org)
PY=""
# Le Python fourni par Apple (/usr/bin/python3) a un Tkinter trop vieux (Tk 8.5) :
# la fenêtre reste vide. On exige Tk 8.6 ou plus.
for c in /Library/Frameworks/Python.framework/Versions/*/bin/python3 \
         /usr/local/bin/python3 /opt/homebrew/bin/python3; do
  if [ -x "$c" ] && "$c" -c "import tkinter,sys; sys.exit(0 if tkinter.TkVersion>=8.6 else 1)" >/dev/null 2>&1; then PY="$c"; fi
done
if [ -z "$PY" ]; then
  echo "Il faut le Python de python.org (celui d'Apple affiche une fenêtre vide)."
  echo "Installe-le depuis https://www.python.org/downloads/macos/ (gros bouton jaune), puis relance."
  open "https://www.python.org/downloads/macos/"
  read -n 1 -s -r -p "Appuie sur une touche pour fermer..."
  exit 1
fi
echo "Python utilisé : $PY"

# 2. Certificats (pour que la connexion à GitHub marche)
echo "[1/2] Installation des certificats..."
"$PY" -m pip install --upgrade --user certifi -q 2>/dev/null || \
"$PY" -m pip install --upgrade --break-system-packages certifi -q 2>/dev/null

# 3. Construction de l'appli
echo "[2/2] Fabrication de l'application..."
DEST="/Applications"
[ -w "$DEST" ] || DEST="$HOME/Applications"
mkdir -p "$DEST" "$HOME/GitHub-IA"
APP="$DEST/Bibliothèque GitHub.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp bibliotheque_github.py icone.png "$APP/Contents/Resources/"
cp icone.icns "$APP/Contents/Resources/AppIcon.icns"

cat > "$APP/Contents/MacOS/lancer" <<EOF
#!/bin/bash
exec "$PY" "\$(dirname "\$0")/../Resources/bibliotheque_github.py" 2>>"\$HOME/GitHub-IA/erreurs.log"
EOF
chmod +x "$APP/Contents/MacOS/lancer"

cat > "$APP/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Bibliothèque GitHub</string>
  <key>CFBundleDisplayName</key><string>Bibliothèque GitHub</string>
  <key>CFBundleIdentifier</key><string>fr.tanguy.bibliothequegithub</string>
  <key>CFBundleVersion</key><string>1.0</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>lancer</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>NSHighResolutionCapable</key><true/>
</dict></plist>
EOF
xattr -cr "$APP" 2>/dev/null
touch "$APP"   # rafraîchit l'icône dans le Finder et le Launchpad

echo ""
echo "OK ! L'appli est dans $DEST (et dans le Launchpad)."
echo "Lancement..."
open "$APP"
echo ""
read -n 1 -s -r -p "Appuie sur une touche pour fermer..."
