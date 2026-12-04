#!/usr/bin/env bash
# Nach Änderungen in app/: baut die verschleierte App nach public/ und verschlüsselt app/ neu nach quelle.enc.
#   QUELLE_KEY='…' bash build/veroeffentlichen.sh
# Danach committen und pushen (app/ bleibt durch .gitignore draußen).
set -euo pipefail
cd "$(dirname "$0")/.."
: "${QUELLE_KEY:?QUELLE_KEY fehlt (Schlüssel liegt beim Besitzer)}"
[ -d app ] || { echo "app/ fehlt – erst build/entschluesseln.sh ausführen"; exit 1; }
[ -d node_modules ] || npm install --no-audit --no-fund --silent
OUT=public node scripts/build.mjs
tar czf - app | openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass env:QUELLE_KEY -out quelle.enc
echo "Fertig: public/ gebaut, quelle.enc aktualisiert"
