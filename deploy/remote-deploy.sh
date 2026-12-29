#!/usr/bin/env bash
# Serverda ishlaydi: GitHub Actions'dan kelgan yangi kodni o'rnatadi.
# Kod stdin orqali tar.gz arxiv ko'rinishida keladi.
#
# Bu skript /usr/local/bin/tezkorelchi-deploy ga o'rnatiladi (setup.sh) va
# deploy SSH kaliti faqat shu skriptni ishga tushira oladi (authorized_keys: command=...).
# Yangi kod tekshiruvdan o'tmasa yoki bot ishga tushmasa, eski kod qaytariladi.
set -euo pipefail
umask 077  # yangi fayllarni (baza nusxasi, kutubxonalar) serverdagi boshqa foydalanuvchilar o'qiy olmasin

APP_DIR=/opt/tezkorelchi
APP_USER=bot
SERVICE=tezkorelchi
PY="$APP_DIR/.venv/bin/python"
PIP="$APP_DIR/.venv/bin/pip"

SERVICE_FILE=/etc/systemd/system/$SERVICE.service
CRON_FILE=/etc/cron.d/tezkorelchi-backup
SELF=/usr/local/bin/tezkorelchi-deploy

STAGE=$(mktemp -d)
OLD=$(mktemp -d)
trap 'rm -rf "$STAGE" "$OLD"' EXIT

# Server sozlama faylini yangilaydi (o'zgargan bo'lsa). Eskisi $OLD ga saqlanadi.
sync_config() {
    local src=$1 dst=$2 mode=$3
    [ -f "$src" ] || return 0
    cmp -s "$src" "$dst" && return 0
    [ -f "$dst" ] && cp -a "$dst" "$OLD/$(basename "$dst").bak"
    install -m "$mode" -o root -g root "$src" "$dst"
    echo "    yangilandi: $dst"
}

# Baza, zaxiralar va .env ni faqat bot (va root) ocha oladi: serverda boshqa botlar ham ishlaydi
lock_down() {
    chown -R "$APP_USER:$APP_USER" "$APP_DIR"
    chmod 700 "$APP_DIR" "$APP_DIR/backups"
    chmod 600 "$APP_DIR/.env"
    find "$APP_DIR" -maxdepth 1 -type f -name '*.db*' -exec chmod 600 {} +
    find "$APP_DIR/backups" -type f -exec chmod 600 {} +
}

RESTART_SINCE=""

# Botni qayta ishga tushirib, "Run polling" chiqishini kutadi (kichik serverda ~15 soniya).
restart_and_check() {
    local log
    RESTART_SINCE=$(date '+%Y-%m-%d %H:%M:%S')
    systemctl restart "$SERVICE"
    for _ in $(seq 1 60); do  # 2 daqiqagacha
        sleep 2
        log=$(journalctl -u "$SERVICE" --since "$RESTART_SINCE" --no-pager -o cat)
        grep -q "Traceback" <<<"$log" && return 1
        if grep -q "Run polling" <<<"$log"; then
            sleep 3
            systemctl is-active --quiet "$SERVICE"
            return
        fi
    done
    return 1
}

echo "==> 1. Yangi kod qabul qilinmoqda"
tar -xzf - -C "$STAGE"
[ -f "$STAGE/bot/__main__.py" ] || { echo "XATO: arxivda bot/ topilmadi"; exit 1; }
find "$STAGE/deploy" -type f -exec sed -i 's/\r$//' {} + 2>/dev/null || true
chown -R "$APP_USER:$APP_USER" "$STAGE"
chmod 700 "$STAGE"  # tar bu ruxsatni $APP_DIR ga ham o'tkazadi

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

NEW_SERVICE="$STAGE/deploy/$SERVICE.service"
if [ -f "$NEW_SERVICE" ]; then
    # Xavfsizlik: bot hech qachon root sifatida ishlamasin
    grep -qx "User=$APP_USER" "$NEW_SERVICE" || { echo "XATO: $SERVICE.service da 'User=$APP_USER' bo'lishi shart"; exit 1; }
    grep -q '^ExecStart=' "$NEW_SERVICE" || { echo "XATO: $SERVICE.service da ExecStart yo'q"; exit 1; }
fi

echo "==> 5. Kod almashtirilmoqda"
rm -rf "$APP_DIR/bot"
tar -C "$STAGE" -cf - . | tar -C "$APP_DIR" -xf -
lock_down

echo "==> 6. Server sozlamalari"
sync_config "$APP_DIR/deploy/$SERVICE.service" "$SERVICE_FILE" 644
sync_config "$APP_DIR/deploy/tezkorelchi-backup.cron" "$CRON_FILE" 644
systemctl daemon-reload

echo "==> 7. Bot qayta ishga tushirilmoqda"
if restart_and_check; then
    # Deploy skriptining o'zi oxirida yangilanadi: keyingi deploy'dan boshlab ishlaydi.
    # install yangi fayl yaratadi, shuning uchun hozir ishlab turgan nusxaga ta'sir qilmaydi.
    sync_config "$APP_DIR/deploy/remote-deploy.sh" "$SELF" 755
    echo "==> ✅ Muvaffaqiyatli! Bot yangi kod bilan ishlayapti."
    exit 0
fi

echo "==> ❌ Yangi kod bilan bot ishga tushmadi. Loglar:"
journalctl -u "$SERVICE" --since "$RESTART_SINCE" -n 30 --no-pager -o cat | grep -v -E '[0-9]{8,}:[A-Za-z0-9_-]{30,}' || true

echo "==> ↩️  Eski kod qaytarilmoqda"
rm -rf "$APP_DIR/bot"
cp -a "$OLD/bot" "$OLD/requirements.txt" "$APP_DIR/"
lock_down
[ -f "$OLD/$SERVICE.service.bak" ] && install -m 644 -o root -g root "$OLD/$SERVICE.service.bak" "$SERVICE_FILE"
[ -f "$OLD/tezkorelchi-backup.bak" ] && install -m 644 -o root -g root "$OLD/tezkorelchi-backup.bak" "$CRON_FILE"
systemctl daemon-reload
sudo -u "$APP_USER" "$PIP" install -q -r "$APP_DIR/requirements.txt"
if restart_and_check; then
    echo "==> Eski versiya tiklandi, bot ishlayapti."
else
    echo "==> DIQQAT: eski versiya ham ishga tushmadi!"
fi
exit 1
