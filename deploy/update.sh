#!/usr/bin/env bash
# GitHub ishlamay qolganda: kodni kompyuterdan to'g'ridan-to'g'ri serverga o'rnatish.
# Serverdagi xuddi GitHub ishlatadigan skript ishlaydi: zaxira, tekshiruv, xato bo'lsa orqaga qaytarish.
# Ishlatish (loyiha papkasida, Git Bash'da):  bash deploy/update.sh
set -euo pipefail

SERVER="${SERVER:-ubuntu@130.61.249.216}"
KEY="${KEY:-$HOME/.ssh/oracle_tezkorelchi}"

cd "$(dirname "$0")/.."
# Faqat git'dagi fayllar ketadi: .env, baza va loglar kompyuterda qoladi
git ls-files -z | tar --null -T - -czf - \
| ssh -i "$KEY" -o BatchMode=yes "$SERVER" "sudo /usr/local/bin/tezkorelchi-deploy"
