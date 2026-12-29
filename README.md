# ⏰ Eslatma bot

Foydalanuvchi qiladigan ishining nomini va vaqtini yozadi. Bot esa o'sha vaqtdan oldin
belgilangan oraliqlarda (2 soat, 1 soat, 15 daqiqa oldin yoki aynan vaqtida) eslatadi.
Foydalanuvchi o'zgartirmasa, standart tanlov: **2 soat, 1 soat, 15 daqiqa oldin va aynan vaqtida**.

**Stack:** Python 3.12 · aiogram 3 · SQLAlchemy 2 (async) · SQLite

## Ishga tushirish

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux / macOS

pip install -r requirements.txt
copy .env.example .env          # Linux: cp .env.example .env
```

`.env` faylga @BotFather dan olingan `BOT_TOKEN` ni yozing, keyin:

```bash
python -m bot
```

## Loyiha tuzilmasi

```
bot/
├── __main__.py          # kirish nuqtasi: bot, dispatcher, scheduler
├── config.py            # .env dan sozlamalarni o'qish
├── i18n.py              # tillar: t("kalit") joriy tildagi matnni beradi
├── locales/             # matnlar: uz.py, ru.py, en.py
├── states.py            # FSM holatlari (yangi ish qo'shish qadamlari)
├── db/
│   ├── models.py        # User, Task, Reminder jadvallari
│   ├── base.py          # engine va session
│   └── repo.py          # barcha so'rovlar
├── handlers/
│   ├── admin.py         # /stats, /backup (faqat admin)
│   ├── common.py        # /start, /help, bekor qilish
│   ├── new_task.py      # yangi ish: nom -> sana -> soat -> eslatmalar
│   ├── tasks.py         # ro'yxat, bugun, bajarildi / o'chirish / keyinroq
│   ├── edit_task.py     # ishni tahrirlash
│   ├── settings.py      # til, vaqt zonasi, qat'iy rejim, budilnik ovozi, o'qib berish
│   ├── voice.py         # ovozli xabar: matnga aylanadi, keyin yozilgandek ishlanadi
│   └── fallback.py      # eskirgan tugmalar, tushunarsiz xabarlar
├── assets/*.mp3         # bildirishnoma uchun 5 ta ovoz (5 soniya / 300 KB gacha)
├── keyboards/
│   ├── reply.py         # pastki menyu
│   ├── inline.py        # inline tugmalar va kalendar
│   └── callbacks.py     # callback ma'lumotlari
├── middlewares/db.py    # har bir handlerga session va user beradi
├── services/
│   ├── backup.py        # kunlik zaxira
│   ├── digest.py        # ertalabki va kechki xulosa
│   ├── heartbeat.py     # healthchecks.io signali
│   ├── profile.py       # bot tavsifi va buyruqlar menyusi
│   ├── parser.py        # "Doktor ertaga 14:30" kabi matnni tushunish (3 tilda, testlari: tests/)
│   ├── stt.py           # ovozli xabarni matnga aylantirish (Gemini)
│   ├── tts.py           # ish nomini ovozga aylantirish
│   └── scheduler.py     # vaqti kelgan eslatmalarni yuborish
└── utils/               # vaqt, takrorlanish qoidalari, matnlar, telegram yordamchilar
```

## Qanday ishlaydi

- Hamma vaqt bazada **UTC** da saqlanadi va foydalanuvchiga uning vaqt zonasida ko'rsatiladi.
- Har bir eslatma `reminders` jadvalida alohida qator bo'ladi. `scheduler` har 10 soniyada
  vaqti kelgan eslatmalarni topib yuboradi. Bot qayta ishga tushsa ham eslatmalar yo'qolmaydi.
- **Qat'iy rejim:** vaqti kelgan eslatmaga javob berilmasa, u takrorlanadi (standart: har 3 daqiqada,
  5 martagacha). Istalgan javob tugmasi takrorni to'xtatadi. Sozlamalarda hamma ishlar uchun,
  eslatma tanlash ekranida esa bitta ish uchun o'chiriladi.
- **Tillar:** o'zbekcha, ruscha, inglizcha. Yangi foydalanuvchiga Telegram tiliga qarab tanlanadi, keyin `/start` ostida
  yoki Sozlamalarda almashtiriladi. Matn o'zgartirilsa, uchala `locales/` faylida ham o'zgartiriladi:
  `python -m pytest -q tests` bittasi tushib qolganini topadi. Yangi til qo'shish yo'li `bot/i18n.py` boshida yozilgan.
- **Takrorlanuvchi ishlar** (`utils/recurrence.py`): "har kuni", "har ish kuni", "har dushanba va juma", "har oy 5".
  Ish bitta qator bo'lib turadi, `due_at` doim navbatdagi vaqt. "Bajarildi" bosilsa yoki javobsiz qolsa, keyingisiga o'tadi.
- **Xulosalar** (`services/digest.py`): ertalab 07:00 (kecha bajarilmay qolgan va bugungi ishlar) va kechqurun 21:00 (kun hisoboti, ertangi reja).
  Takrorlanuvchi ishlarning o'tgan safarlari `occurrences` jadvalida saqlanadi.
  Aytadigan gap bo'lmasa yuborilmaydi.
- **Ish nomini o'qib berish** (standart holatda o'chiq): eslatma ovozli xabar bo'lib keladi (`services/tts.py`,
  `edge-tts`). Xizmat ishlamasa, eslatma oddiy matn bo'lib ketadi.
- **Ovozli xabar** (`handlers/voice.py`, `services/stt.py`): `.env` da `GEMINI_API_KEY` bo'lsa ishlaydi.
  Kunlik soni `counters` jadvalida sanaladi (`services/usage.py`): limitning 80% ida va limit tugaganda adminga xabar boradi.
  Bir odam kuniga 30 tagacha yubora oladi (`VOICE_USER_DAILY_LIMIT`).
- **Haftalik hisobot:** yakshanba kungi kechki xulosaga qo'shiladi (bajarilgan / jami, o'tgan hafta bilan solishtirish).
- **Ulashish:** ish kartochkasidagi 📨 tugmasi inline orqali `t_<kalit>` kartochkasini yuboradi, uni olgan odam
  `/start t_<kalit>` havolasi bilan ishni o'ziga nusxalaydi (`tasks.share_token`).
- **Guruh:** guruhdagi ishlar va sozlamalar guruhniki (`users` jadvalida manfiy ID). Guruhda faqat buyruqlar
  (`/new Majlis ertaga 10:00`), tugmalar va bot xabariga javoblar ishlaydi; oddiy suhbatga bot aralashmaydi.
  Guruh superguruhga aylansa (ID o'zgaradi), ishlar va sozlamalar yangi ID ga ko'chadi (`repo.migrate_group`).
- **Ishni odamga topshirish** (`utils/assign.py`): guruhda `/new @Vali ...` yoki odamning xabariga javob qilib `/new ...`.
  Eslatmada mas'ul belgilanadi, ✅/🗑/✏️ ni faqat u yoki topshirgan odam bosa oladi, aynan vaqtida mas'ulga shaxsan ham yoziladi.
- **Fikr:** `/fikr` (ru/en: `/feedback`) matni adminga yuboriladi.
- **Bitta ish, bitta xabar:** yangi eslatma kelganda o'sha ishning eski eslatmasi chatdan o'chiriladi.
- **O'chirilgan ish** bir kun davomida `deleted` holatida turadi va ↩️ bilan qaytariladi, keyin butunlay o'chadi.
- Telegram vaqtincha ishlamasa, eslatma navbatda qoladi va keyingi tekshiruvda qayta yuboriladi.
- Modelga yangi ustun qo'shilsa, uni `bot/db/base.py` dagi `NEW_COLUMNS` ga ham yozish kerak:
  eski baza ishga tushishda o'zi yangilanadi.

## Testlar

`pip install -r requirements-dev.txt`, keyin `python -m pytest -q tests`. Telegram o'rnida soxta server turadi
(`tests/harness.py`): u xabar uzunligi va tugmalar chegarasini haqiqiy Telegram kabi tekshiradi.
`tests/test_e2e.py` botni yangi foydalanuvchining birinchi kunidan guruh ko'chishigacha to'liq aylanib chiqadi.

Kutubxona versiyalari `requirements.txt` da qotirilgan.

## Server (Oracle Cloud)

Bot Oracle Cloud serverida `tezkorelchi` systemd xizmati sifatida 24/7 ishlaydi.
Buyruqlar loyiha papkasida, Git Bash'da ishga tushiriladi:

**Avtomatik deploy:** `main` ga push qilinsa, GitHub Actions kodni tekshiradi va serverga yuklaydi
([.github/workflows/deploy.yml](.github/workflows/deploy.yml)). Yangi kod ishga tushmasa, serverda
eski versiya avtomatik tiklanadi. Natijani GitHub'dagi **Actions** bo'limida ko'rish mumkin.

| Vazifa | Buyruq |
|---|---|
| Qo'lda deploy (GitHub'siz) | `bash deploy/update.sh` |
| Bazaning nusxasini kompyuterga olish | `bash deploy/backup.sh` |
| Server loglari | `ssh <server> "journalctl -u tezkorelchi -f"` |

**Zaxira nusxalar:**
- har kuni 08:00 (Toshkent) da bot bazaning faylini adminga (`ADMIN_ID`) Telegram orqali yuboradi;
- `/backup`: istalgan payt zaxira olish (faqat admin uchun);
- serverda ham har kuni 03:30 UTC da nusxa olinadi (`/opt/tezkorelchi/backups`, 14 kunlik).

**Monitoring:** bot har 5 daqiqada healthchecks.io ga signal yuboradi (`HEALTHCHECK_URL`, serverdagi `.env` da).
Signal 15 daqiqa kelmasa, emailga xabar keladi. Qo'shimcha: GitHub Actions vaqti-vaqti bilan (amalda har 4–15 soatda) bot ishlayotganini tekshiradi
([.github/workflows/health.yml](.github/workflows/health.yml)). Bot to'xtasa, emailga xabar keladi.
Lokal `.env` da token izohga olingan: bitta token bilan ikki joyda bot ishlay olmaydi.

## Keyingi qadamlar

- [x] Ishni tahrirlash (nom / vaqt)
- [x] Qat'iy rejim va budilnik ovozi
- [x] Ovozli eslatma (TTS)
- [x] Takrorlanuvchi ishlar (har kuni, har hafta, har oy)
- [x] Ertalabki xulosa ("Bugun 3 ta ishingiz bor")
- [ ] FSM uchun Redis (`RedisStorage`), migratsiyalar uchun Alembic
