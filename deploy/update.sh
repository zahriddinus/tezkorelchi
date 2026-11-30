#!/usr/bin/env bash
# Kompyuterdagi yangi kodni serverga yuklab, botni qayta ishga tushirish.
# Ishlatish (loyiha papkasida, Git Bash'da):  bash deploy/update.sh
set -euo pipefail

SERVER="${SERVER:-ubuntu@130.61.249.216}"
KEY="${KEY:-$HOME/.ssh/oracle_tezkorelchi}"
APP_DIR=/opt/tezkorelchi
SSH=(ssh -i "$KEY" -o BatchMode=yes "$SERVER")

cd "$(dirname "$0")/.."

echo "==> 1. Avval bazaning nusxasi olinadi (ehtiyot uchun)"
bash deploy/backup.sh

echo "==> 2. Kod serverga yuklanmoqda"
tar --exclude=.venv --exclude=.git --exclude=.env --exclude='*.db' --exclude='*.log' \
    --exclude=__pycache__ --exclude=.vscode --exclude=backups -czf - . \
| "${SSH[@]}" "sudo tar -xzf - -C $APP_DIR \
    && sudo find $APP_DIR/deploy -type f -exec sed -i 's/\r\$//' {} + \
    && sudo chown -R bot:bot $APP_DIR"

echo "==> 3. Kutubxonalar yangilanmoqda"
"${SSH[@]}" "sudo -u bot $APP_DIR/.venv/bin/pip install -q -r $APP_DIR/requirements.txt"

echo "==> 4. Bot qayta ishga tushirilmoqda"
"${SSH[@]}" "sudo systemctl restart tezkorelchi && sleep 5 \
    && echo \"    Holat: \$(systemctl is-active tezkorelchi)\" \
    && sudo journalctl -u tezkorelchi -n 3 --no-pager -o cat"

echo "==> Tayyor!"
