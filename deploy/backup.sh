#!/usr/bin/env bash
# Serverdagi bazaning nusxasini kompyuterga yuklab olish.
# Ishlatish (loyiha papkasida, Git Bash'da):  bash deploy/backup.sh
set -euo pipefail

SERVER="${SERVER:-ubuntu@130.61.249.216}"
KEY="${KEY:-$HOME/.ssh/oracle_tezkorelchi}"
APP_DIR=/opt/tezkorelchi

cd "$(dirname "$0")/.."
mkdir -p backups
OUT="backups/bot-$(date +%Y-%m-%d_%H%M).db"

# sqlite3 backup API: bot ishlab turgan paytda ham to'g'ri nusxa oladi
ssh -i "$KEY" -o BatchMode=yes "$SERVER" "
    cd $APP_DIR &&
    sudo -u bot .venv/bin/python -c \"import sqlite3; sqlite3.connect('bot.db').backup(sqlite3.connect('/tmp/tezkorelchi-snap.db'))\" &&
    sudo cat /tmp/tezkorelchi-snap.db && sudo rm -f /tmp/tezkorelchi-snap.db
" > "$OUT"

echo "==> Baza nusxasi saqlandi: $OUT ($(wc -c < "$OUT") bayt)"
