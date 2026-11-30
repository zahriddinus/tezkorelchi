#!/usr/bin/env bash
# Serverda ishlaydi: GitHub Actions'dan kelgan yangi kodni o'rnatadi.
# Kod stdin orqali tar.gz arxiv ko'rinishida keladi.
#
# Bu skript /usr/local/bin/tezkorelchi-deploy ga o'rnatiladi (setup.sh) va
# deploy SSH kaliti faqat shu skriptni ishga tushira oladi (authorized_keys: command=...).
# Yangi kod tekshiruvdan o'tmasa yoki bot ishga tushmasa, eski kod qaytariladi.
set -euo pipefail

APP_DIR=/opt/tezkorelchi
APP_USER=bot
SERVICE=tezkorelchi
PY="$APP_DIR/.venv/bin/python"
PIP="$APP_DIR/.venv/bin/pip"

STAGE=$(mktemp -d)
OLD=$(mktemp -d)
trap 'rm -rf "$STAGE" "$OLD"' EXIT

restart_and_check() {
    local since
    since=$(date '+%Y-%m-%d %H:%M:%S')
    systemctl restart "$SERVICE"
    sleep 10
    systemctl is-active --quiet "$SERVICE" || return 1
    journalctl -u "$SERVICE" --since "$since" --no-pager | grep -q "Run polling" || return 1
    ! journalctl -u "$SERVICE" --since "$since" --no-pager | grep -q "Traceback"
}

echo "==> 1. Yangi kod qabul qilinmoqda"
tar -xzf - -C "$STAGE"
[ -f "$STAGE/bot/__main__.py" ] || { echo "XATO: arxivda bot/ topilmadi"; exit 1; }
find "$STAGE/deploy" -type f -exec sed -i 's/\r$//' {} + 2>/dev/null || true
chown -R "$APP_USER:$APP_USER" "$STAGE"
chmod 755 "$STAGE"

echo "==> 2. Baza va eski kodning zaxirasi"
mkdir -p "$APP_DIR/backups"
chown "$APP_USER:$APP_USER" "$APP_DIR/backups"
sudo -u "$APP_USER" "$PY" -c "
import sqlite3, datetime
name = 'backups/predeploy-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S') + '.db'
sqlite3.connect('$APP_DIR/bot.db').backup(sqlite3.connect('$APP_DIR/' + name))
print('    ' + name)
"
ls -1t "$APP_DIR"/backups/predeploy-*.db 2>/dev/null | tail -n +6 | xargs -r rm -f  # oxirgi 5 tasi qoladi
cp -a "$APP_DIR/bot" "$APP_DIR/requirements.txt" "$OLD/"

echo "==> 3. Kutubxonalar"
sudo -u "$APP_USER" "$PIP" install -q -r "$STAGE/requirements.txt"

echo "==> 4. Yangi kod tekshirilmoqda"
sudo -u "$APP_USER" bash -c "cd '$STAGE' && '$PY' -c 'from bot.handlers import get_root_router; get_root_router(); import bot.__main__'"

echo "==> 5. Kod almashtirilmoqda"
rm -rf "$APP_DIR/bot"
tar -C "$STAGE" -cf - . | tar -C "$APP_DIR" -xf -
chown -R "$APP_USER:$APP_USER" "$APP_DIR"
chmod 600 "$APP_DIR/.env"

echo "==> 6. Bot qayta ishga tushirilmoqda"
if restart_and_check; then
    echo "==> ✅ Muvaffaqiyatli! Bot yangi kod bilan ishlayapti."
    exit 0
fi

echo "==> ❌ Yangi kod bilan bot ishga tushmadi. Loglar:"
journalctl -u "$SERVICE" -n 30 --no-pager -o cat | grep -v -E '[0-9]{8,}:[A-Za-z0-9_-]{30,}' || true

echo "==> ↩️  Eski kod qaytarilmoqda"
rm -rf "$APP_DIR/bot"
cp -a "$OLD/bot" "$OLD/requirements.txt" "$APP_DIR/"
chown -R "$APP_USER:$APP_USER" "$APP_DIR"
sudo -u "$APP_USER" "$PIP" install -q -r "$APP_DIR/requirements.txt"
if restart_and_check; then
    echo "==> Eski versiya tiklandi, bot ishlayapti."
else
    echo "==> DIQQAT: eski versiya ham ishga tushmadi!"
fi
exit 1
