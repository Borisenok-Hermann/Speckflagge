#!/usr/bin/env bash
# Entpackt den lesbaren Quellcode der App nach app/ (wird nie committet).
# Schlüssel: nur beim Besitzer, nicht auf GitHub.
#   QUELLE_KEY='…' bash build/entschluesseln.sh
set -euo pipefail
cd "$(dirname "$0")/.."
: "${QUELLE_KEY:?QUELLE_KEY fehlt (Schlüssel liegt beim Besitzer)}"
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass env:QUELLE_KEY -in quelle.enc | tar xzf -
echo "Lesbarer Quellcode: app/"
