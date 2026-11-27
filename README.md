# ⏰ Eslatma bot

Foydalanuvchi qiladigan ishining nomini va vaqtini yozadi. Bot esa o'sha vaqtdan oldin
belgilangan oraliqlarda (1 kun, 3 soat, 2 soat, 1 soat, 30, 15, 10 daqiqa oldin yoki aynan vaqtida) eslatadi.
Foydalanuvchi o'zgartirmasa, standart tanlov: **2 soat, 1 soat, 15 daqiqa oldin va aynan vaqtida**.

**Stack:** Python 3.11+ · aiogram 3 · SQLAlchemy 2 (async) · SQLite / PostgreSQL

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
├── states.py            # FSM holatlari (yangi ish qo'shish qadamlari)
├── db/
│   ├── models.py        # User, Task, Reminder jadvallari
│   ├── base.py          # engine va session
│   └── repo.py          # barcha so'rovlar
├── handlers/
│   ├── common.py        # /start, /help, bekor qilish
│   ├── new_task.py      # yangi ish: nom -> sana -> soat -> eslatmalar
│   ├── tasks.py         # ro'yxat, bugun, bajarildi / o'chirish / keyinroq
│   └── settings.py      # vaqt zonasi
├── keyboards/
│   ├── reply.py         # pastki menyu
│   ├── inline.py        # inline tugmalar va kalendar
│   └── callbacks.py     # callback ma'lumotlari
├── middlewares/db.py    # har bir handlerga session va user beradi
├── services/
│   ├── parser.py        # "Doktor ertaga 14:30" kabi matnni tushunish
│   └── scheduler.py     # vaqti kelgan eslatmalarni yuborish
└── utils/               # vaqt, matn formatlash, telegram yordamchilar
```

## Qanday ishlaydi

- Hamma vaqt bazada **UTC** da saqlanadi va foydalanuvchiga uning vaqt zonasida ko'rsatiladi.
- Har bir eslatma `reminders` jadvalida alohida qator bo'ladi. `scheduler` har 30 soniyada
  vaqti kelgan eslatmalarni topib yuboradi. Bot qayta ishga tushsa ham eslatmalar yo'qolmaydi.

## Keyingi qadamlar

- [ ] Ishni tahrirlash (nom / vaqt)
- [ ] Takrorlanuvchi ishlar (har kuni, har hafta)
- [ ] Ertalabki xulosa ("Bugun 3 ta ishingiz bor")
- [ ] FSM uchun Redis (`RedisStorage`), migratsiyalar uchun Alembic
