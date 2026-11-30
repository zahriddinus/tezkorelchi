#!/usr/bin/env bash
# Ubuntu/Debian serverga botni o'rnatish (yoki yangilash).
# Ishlatish:  sudo bash setup.sh
set -euo pipefail

REPO_URL="https://github.com/zahriddinus/tezkorelchi.git"
APP_DIR="/opt/tezkorelchi"
APP_USER="bot"
SERVICE="tezkorelchi"

echo "==> 1. Kerakli paketlar"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y git curl ca-certificates

# Bot Python 3.10+ talab qiladi. Eski Ubuntu (20.04) da 3.8 bo'ladi:
# shunda uv yordamida alohida Python 3.12 yuklab olinadi (/opt/python ga).
NEED_UV=0
if python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
    apt-get install -y python3-venv python3-pip
else
    NEED_UV=1
    if ! command -v uv &>/dev/null; then
        curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin INSTALLER_NO_MODIFY_PATH=1 sh
    fi
    export UV_PYTHON_INSTALL_DIR=/opt/python
    uv python install 3.12
fi

# RAM kichik (1 GB) serverlar uchun swap: pip o'rnatishda xotira yetmay qolmasin
if [ ! -f /swapfile ]; then
    fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
    echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "==> 2. Bot uchun alohida foydalanuvchi"
id -u "$APP_USER" &>/dev/null || useradd --system --create-home --shell /usr/sbin/nologin "$APP_USER"

echo "==> 3. Kodni yuklab olish"
if [ -d "$APP_DIR/.git" ]; then
    git -C "$APP_DIR" pull --ff-only
elif [ -d "$APP_DIR/bot" ]; then
    echo "    Kod allaqachon serverga ko'chirilgan (private repo), git o'tkazib yuborildi"
else
    git clone "$REPO_URL" "$APP_DIR"
fi

echo "==> 4. Virtual muhit va kutubxonalar"
if [ "$NEED_UV" = 1 ]; then
    [ -x "$APP_DIR/.venv/bin/python" ] || uv venv --seed --python 3.12 "$APP_DIR/.venv"
else
    python3 -m venv "$APP_DIR/.venv"
fi
echo "    Python: $("$APP_DIR/.venv/bin/python" --version)"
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

echo "==> 6. Har kuni bazaning zaxira nusxasi (03:30 UTC, oxirgi 14 kun saqlanadi)"
cat > /etc/cron.d/tezkorelchi-backup <<CRON
30 3 * * * $APP_USER cd $APP_DIR && mkdir -p backups && .venv/bin/python -c "import sqlite3,datetime; sqlite3.connect('bot.db').backup(sqlite3.connect('backups/bot-'+str(datetime.date.today())+'.db'))" && find backups -name 'bot-*.db' -mtime +14 -delete
CRON
chmod 644 /etc/cron.d/tezkorelchi-backup

echo "==> 7. GitHub Actions deploy skripti"
install -m 755 -o root -g root "$APP_DIR/deploy/remote-deploy.sh" /usr/local/bin/tezkorelchi-deploy

echo "==> 8. systemd xizmati"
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
