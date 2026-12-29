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

# sqlite3 backup API: bot ishlab turgan paytda ham to'g'ri nusxa oladi.
# Vaqtinchalik nusxani serverda faqat bot foydalanuvchisi o'qiy oladi va u darhol o'chiriladi.
ssh -i "$KEY" -o BatchMode=yes "$SERVER" "sudo -u bot bash -s -- $APP_DIR" > "$OUT" <<'REMOTE'
set -euo pipefail
umask 077
cd "$1"
SNAP=$(mktemp)
trap 'rm -f "$SNAP"' EXIT
.venv/bin/python -c "import sqlite3, sys; sqlite3.connect('bot.db').backup(sqlite3.connect(sys.argv[1]))" "$SNAP"
cat "$SNAP"
REMOTE

echo "==> Baza nusxasi saqlandi: $OUT ($(wc -c < "$OUT") bayt)"
