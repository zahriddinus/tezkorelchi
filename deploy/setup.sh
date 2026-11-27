#!/usr/bin/env bash
# Ubuntu/Debian serverga botni o'rnatish (yoki yangilash).
# Ishlatish:  sudo bash setup.sh
set -euo pipefail

REPO_URL="https://github.com/zahriddinus/tezkorelchi.git"
APP_DIR="/opt/tezkorelchi"
APP_USER="bot"
SERVICE="tezkorelchi"

echo "==> 1. Kerakli paketlar"
apt-get update -y
apt-get install -y python3 python3-venv python3-pip git

echo "==> 2. Bot uchun alohida foydalanuvchi"
id -u "$APP_USER" &>/dev/null || useradd --system --create-home --shell /usr/sbin/nologin "$APP_USER"

echo "==> 3. Kodni yuklab olish"
if [ -d "$APP_DIR/.git" ]; then
    git -C "$APP_DIR" pull --ff-only
else
    git clone "$REPO_URL" "$APP_DIR"
fi

echo "==> 4. Virtual muhit va kutubxonalar"
python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install -q --upgrade pip
"$APP_DIR/.venv/bin/pip" install -q -r "$APP_DIR/requirements.txt"

echo "==> 5. .env fayli"
if [ ! -f "$APP_DIR/.env" ]; then
    cp "$APP_DIR/.env.example" "$APP_DIR/.env"
    sed -i 's/^BOT_TOKEN=.*/BOT_TOKEN=/' "$APP_DIR/.env"
    echo "!!! $APP_DIR/.env yaratildi. BOT_TOKEN ni yozing:  nano $APP_DIR/.env"
fi
chown -R "$APP_USER:$APP_USER" "$APP_DIR"
chmod 600 "$APP_DIR/.env"

echo "==> 6. systemd xizmati"
cp "$APP_DIR/deploy/$SERVICE.service" "/etc/systemd/system/$SERVICE.service"
systemctl daemon-reload
systemctl enable "$SERVICE"

if grep -qE '^BOT_TOKEN=.+' "$APP_DIR/.env"; then
    systemctl restart "$SERVICE"
    sleep 3
    systemctl --no-pager status "$SERVICE" | head -n 15
    echo "==> Tayyor! Loglar:  journalctl -u $SERVICE -f"
else
    echo "==> Token yozilgach ishga tushiring:  systemctl restart $SERVICE"
fi
