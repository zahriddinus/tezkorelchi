"""O'zbekcha matnlar (asosiy til)."""

TEXTS = {
    # ---------- Sana va vaqt ----------
    "months": ["yanvar", "fevral", "mart", "aprel", "may", "iyun",
               "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"],
    "months_title": ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
                     "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"],
    "weekdays_short": ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"],
    "today": "Bugun",
    "tomorrow": "Ertaga",
    "after_tomorrow": "Indinga",
    "date": "{day}-{month}",
    "days": "{n} kun",
    "hours": "{n} soat",
    "minutes": "{n} daqiqa",

    # ---------- Takrorlanish ----------
    "repeat_once": "Bir marta",
    "repeat_daily": "Har kuni",
    "repeat_workdays": "Ish kunlari (Du–Ju)",
    "repeat_weekly": "Har {days}",
    "repeat_weekdays": ["dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba", "yakshanba"],
    "repeat_monthly": "Har oyning {day}-kuni",

    # ---------- Pastki menyu ----------
    "menu_new": "➕ Yangi ish",
    "menu_tasks": "📋 Ishlarim",
    "menu_today": "📅 Bugun",
    "menu_settings": "⚙️ Sozlamalar",
    "menu_placeholder": "Masalan: Doktorga borish ertaga 14:30",

    # ---------- Boshlash va yordam ----------
    "start": (
        "👋 Salom, <b>{name}</b>!\n\n"
        "Men ishlaringizni eslatib turaman ⏰\n"
        "Nima qilmoqchi ekaningizni va qachonligini yozing. "
        "Vaqti yaqinlashganda sizga xabar beraman.\n\n"
        "🌍 Vaqt zonangiz: {tz} (⚙️ Sozlamalar bo'limida o'zgartirsa bo'ladi)"
    ),
    "privacy": (
        "🔒 <i>Ishlaringiz faqat eslatma yuborish uchun saqlanadi va begonalarga ko'rsatilmaydi. "
        "Tashqi xizmatga faqat ikki holatda yuboriladi: 🎤 ovozli xabaringizni matnga Google aylantiradi "
        "(u ovozdan o'z xizmatlarini yaxshilash uchun foydalanishi mumkin), "
        "🗣 o'qib berishni o'zingiz yoqsangiz, ish nomini Microsoft ovozga aylantiradi.</i>"
    ),
    "help": (
        "📖 <b>Qanday ishlatiladi?</b>\n\n"
        "<b>1-usul (oson):</b> ➕ <b>Yangi ish</b> tugmasini bosing, "
        "keyin bot nima qilishni so'raydi.\n\n"
        "<b>2-usul (tez):</b> bitta xabarda yozing:\n"
        "• <code>Doktorga borish ertaga 14:30</code>\n"
        "• <code>Majlis dushanba soat 3 da</code>\n"
        "• <code>Tug'ilgan kun 25-dekabr 10:00</code>\n"
        "• <code>Choy ichish 30 daqiqadan keyin</code>\n"
        "• <code>Dori ichish har kuni 21:00</code>\n"
        "• <code>Ingliz tili har dushanba 18:00</code>\n"
        "• <code>Kvartira to'lovi har oy 5 10:00</code>\n\n"
        "Keyin qachon eslatishni tanlaysiz. O'zgartirmasangiz: 2 soat, 1 soat, "
        "15 daqiqa oldin va aynan vaqtida eslataman.\n\n"
        "🔁 Vaqti kelganda javob bermasangiz, yana bir necha marta eslataman. "
        "Buni ⚙️ Sozlamalarda o'zgartirsa yoki o'chirsa bo'ladi.\n\n"
        "↩️ Eslatmaga javob qilib yangi vaqtni yozsangiz (masalan, <code>ertaga 9:00</code>), ish o'sha vaqtga ko'chadi.\n\n"
        "☀️ Har kuni 07:00 da kecha qolgan va bugungi ishlaringizni, 🌙 21:00 da esa kun natijasi va ertangi "
        "rejani yuboraman (vaqtini Sozlamalarda o'zgartirasiz).\n\n"
        "<b>Buyruqlar:</b>\n"
        "/new — yangi ish\n"
        "/tasks — ishlarim\n"
        "/today — bugungi ishlar\n"
        "/settings — til, vaqt zonasi, ovozlar, takrorlash, xulosalar\n"
        "/fikr — taklif yoki muammo yozish\n"
        "/share — botni do'stlarga ulashish\n"
        "/cancel — bekor qilish"
    ),
    "cancelled": "❌ Bekor qilindi.\n\n✍️ Yangi ishni pastdan yozing yoki ovozli xabar yuboring.",
    "stale_button": (
        "⌛ Bu tugma eskirgan (bot yangilangan bo'lishi mumkin).\n\n"
        "Qaytadan boshlang: ➕ Yangi ish yoki 📋 Ishlarim."
    ),

    # ---------- Ovozli va boshqa xabarlar ----------
    "voice_note": "🎤 Yozish o'rniga ovozli xabar yuborsangiz ham bo'ladi. <i>Uni matnga Google xizmati aylantiradi.</i>",
    "voice_heard": "🎤 Eshitdim: <i>{text}</i>",
    "voice_unsupported": "🎤 Ovozli xabarni hozircha tushunmayman. Iltimos, yozib yuboring.\nMasalan: <code>Majlis ertaga 10:00</code>",
    "btn_voice_retry": "🔄 Qaytadan aytaman",
    "btn_voice_fix": "✏️ Tuzatib yozaman",
    "voice_retry": "🎙 Mayli, qaytadan ayting yoki yozib yuboring.",
    "voice_retry_late": "Bu ovozli xabar bo'yicha ish allaqachon davom etgan. Yangi ovozli xabar yuboring.",
    "voice_too_long": "🎤 Ovozli xabar juda uzun. {limit} soniyadan qisqaroq gapiring.",
    "voice_day_limit": "🎤 Bugungi ovozli xabarlar soni tugadi (kuniga {limit} ta). Ertaga yana gapirsangiz bo'ladi, hozir esa yozib yuboring.",
    "voice_failed": "🎤 Hozir ovozni matnga aylantirib bo'lmadi. Birozdan keyin qayta urinib ko'ring yoki yozib yuboring.",
    "voice_empty": "🎤 Gapni eshita olmadim. Telefonga yaqinroq gapiring yoki yozib yuboring.",
    "only_text": "🤔 Men matnni tushunaman. Ish nomini va vaqtini yozing.\nMasalan: <code>Majlis ertaga 10:00</code>",
    "unknown_command": "🤔 Bunday buyruq yo'q. Hamma buyruqlar: /help",

    # ---------- Umumiy tugma va javoblar ----------
    "btn_cancel": "❌ Bekor qilish",
    "btn_back": "⬅️ Orqaga",
    "btn_type_time": "⌨️ O'zim kiritaman",
    "btn_off": "🔕 O'chirilgan",
    "btn_not_needed": "Kerak emas",
    "saved": "✅ Saqlandi",
    "state_off": "o'chirilgan",
    "unknown_value": "Noma'lum qiymat",

    # ---------- Yangi ish ----------
    "ask_title": (
        "📝 <b>Qanday ish?</b>\nNomini yozing.\n\n"
        "💡 Bir xabarda ham yozsa bo'ladi: <code>Doktorga borish ertaga 14:30</code>"
    ),
    "ask_date": "📅 <b>Qachon?</b>\nTanlang yoki sanani yozing (masalan <code>28.11</code>).",
    "btn_other_date": "📅 Boshqa sana",
    "ask_time": (
        "🕑 <b>Soat nechida?</b>\n"
        "Tayyor vaqtlardan tanlang yoki o'zingiz yozing (masalan <code>14:30</code>)."
    ),
    "btn_other_time": "⌨️ Boshqa vaqt kiritish",
    "type_time": (
        "⌨️ <b>Vaqtni yozing:</b>\n"
        "Masalan: <code>14:30</code>, <code>9:15</code> yoki shunchaki <code>18</code>"
    ),
    "offsets_hint": "🔔 <b>Qachon eslatay?</b> ✅ belgilangan vaqtlarda eslataman, kerakmasini bosib o'chiring.",
    "nag_hint": (
        "🔁 Vaqti kelganda javob bermasangiz, har {interval} daqiqada yana {count} martagacha eslataman."
    ),
    "ask_repeat": "🔄 <b>Qanday takrorlansin?</b>",
    "btn_offset_exact": "Aynan vaqtida",
    "btn_offset_before": "{offset} oldin",
    "btn_nag": "🔁 Javob bermagunimcha takrorla",
    "btn_repeat": "🔄 Takrorlanish: {rule}",
    "btn_save": "💾 Saqlash",
    "use_buttons": "👆 Iltimos, yuqoridagi tugmalardan birini tanlang.",
    "date_not_understood": (
        "🤔 Sanani tushunmadim. Masalan: <code>28.11</code>, <code>ertaga</code> yoki <code>dushanba</code>"
    ),
    "time_not_understood": (
        "🤔 Vaqtni tushunmadim. Masalan: <code>14:30</code>, <code>9:15</code> yoki <code>18</code>"
    ),
    "bad_date": (
        "🤔 Sanani tushunmadim: bunday kun yo'q yoki bir nechta sana yozilgan.\n"
        "Bitta aniq sana yozing. Masalan: <code>Majlis 25-dekabr 10:00</code>"
    ),
    "date_passed": "⏳ Bu sana o'tib ketgan. Boshqa sana kiriting.",
    "time_passed": "⏳ Bu vaqt o'tib ketgan. Boshqa vaqt kiriting.",
    "date_passed_alert": "Bu sana o'tib ketgan",
    "time_passed_alert": "Bu vaqt o'tib ketgan",
    "title_missing": "📝 Ish nomini ham yozing. Masalan: <code>Dori ichish har kuni 21:00</code>",
    "too_long": "✂️ Juda uzun. {limit} ta belgidan qisqaroq yozing.",
    "expired_while_adding": "⏳ Vaqt o'tib ketdi. Ishni qaytadan qo'shing.",
    "pick_offset_alert": "Kamida bitta eslatma vaqtini tanlang",
    "task_saved": "✅ <b>Saqlandi!</b>",
    "tasks_saved": "✅ <b>{n} ta ish saqlandi!</b>",
    "task_changed": "✏️ <b>O'zgartirildi!</b>",

    # ---------- Saqlangandan keyingi taklif ----------
    "tip_start": "💡 <b>Ixtiyoriy:</b> eslatmalarni kuchaytirishni xohlaysizmi?",
    "tip_voice": (
        "🗣 Vaqti kelganda ish nomini ovoz chiqarib o'qiyman "
        "<i>(ovozni Microsoft xizmati tayyorlaydi, ish nomi unga yuboriladi)</i>."
    ),
    "tip_sound": (
        "🔊 Eslatmalar budilnik ohangi bilan keladi.\n\n"
        "Hech narsa tanlamasangiz ham, vaqtida eslataman."
    ),
    "btn_tip_voice": "🗣 Ish nomini o'qib bersin",
    "btn_tip_sound": "🔊 Budilnik ohangini o'rnatish",
    "tip_declined": "👌 Mayli. Keyin kerak bo'lsa: <b>⚙️ Sozlamalar → 🔔 Eslatmalar</b>.",

    # ---------- Ish kartasi va ro'yxatlar ----------
    "overdue_mark": "⚠️ <i>Vaqti o'tgan</i>",
    "card_reminders": "🔔 <b>Eslatmalar:</b>",
    "card_nag": "🔁 <i>Javob bermaguningizcha takrorlayman</i>",
    "label_repeat": "takroriy eslatma",
    "label_snooze": "qayta eslatma",
    "label_exact": "aynan vaqtida",
    "label_before": "{offset} oldin",
    "btn_done": "✅ Bajarildi",
    "btn_delete": "🗑 O'chirish",
    "btn_delete_all": "🗑 Butunlay o'chirish",
    "btn_edit": "✏️ Tahrirlash",
    "btn_to_list": "⬅️ Ro'yxatga",
    "btn_ack": "👌 Ko'rdim",
    "btn_snooze": "⏰ {n} daq",
    "btn_snooze_hour": "⏰ 1 soat",
    "btn_snooze_day": "⏰ Ertaga",
    "tasks_empty": (
        "📭 Hozircha rejalashtirilgan ishlar yo'q.\n\n"
        "Yangi ish qo'shish uchun <b>➕ Yangi ish</b> tugmasini bosing."
    ),
    "tasks_title": "📋 <b>Ishlarim</b> ({n} ta)",
    "tasks_footer": "Batafsil ko'rish uchun ishni tanlang 👇",
    "today_empty": "☀️ Bugun uchun ishlar yo'q. Dam oling!",
    "today_title": "📅 <b>Bugungi ishlar</b> ({n} ta)",
    "task_done": "✅ <b>Bajarildi!</b>",
    "next_time": "🔄 Keyingisi: <b>{when}</b>",
    "well_done": "Barakalla! 👏",
    "task_deleted": "🗑 O'chirildi: <s>{title}</s>",
    "task_deleted_alert": "O'chirildi",
    "btn_restore": "↩️ Qaytarish",
    "task_restored": "↩️ <b>Qaytarildi!</b>",
    "acknowledged": "👌 <i>Ko'rdingiz. Ish ro'yxatda qoldi.</i>",
    "acknowledged_alert": "Yaxshi, boshqa takrorlamayman 👌",
    "snoozed": "⏰ <i>Yana eslataman: {when}</i>",
    "snoozed_alert": "Mayli 👌",
    "task_closed": "Bu ish allaqachon yopilgan.",
    "task_not_found": "🤷 Bu ish topilmadi (o'chirilgan yoki bajarilgan bo'lishi mumkin).",

    # ---------- Tahrirlash ----------
    "edit_menu": (
        "✏️ <b>Nimani o'zgartiramiz?</b>\n"
        "<i>📝 Nomini bossangiz, nom yozish maydoniga chiqadi: tahrirlab yuboring.</i>"
    ),
    "btn_edit_title": "📝 Nomini",
    "btn_edit_when": "🕑 Sana va vaqtni",
    "btn_edit_offsets": "🔔 Eslatmalarni",
    "btn_edit_old_title": "✏️ Eski nomni tahrirlash",
    "edit_title": (
        "📌 Joriy nom: <code>{title}</code>\n"
        "<i>(ustiga bossangiz nusxalanadi)</i>\n\n"
        "📝 <b>Yangi nomini yozing</b> yoki <b>✏️ Eski nomni tahrirlash</b> "
        "tugmasini bosing, shunda nom yozish maydoniga chiqadi."
    ),
    "edit_impossible": "Bu ishni tahrirlab bo'lmaydi (o'chirilgan yoki bajarilgan).",
    "edit_passed": "Ish vaqti o'tib ketgan. Avval sana va vaqtni o'zgartiring.",
    "empty_title": "📝 Nom bo'sh bo'lmasin. Yangi nomini yozing.",

    # ---------- Eslatma xabari ----------
    "remind_last": "🚨 <b>Oxirgi eslatma!</b>",
    "remind_again": "🔔 <b>{n}-eslatma</b> (javobingizni kutyapman)",
    "remind_snoozed": "🔁 <b>Eslatma</b>",
    "remind_now": "⏰ <b>Vaqti keldi!</b>",
    "remind_before": "🔔 <b>{offset} qoldi</b>",
    "remind_question": "Bajardingizmi?",

    # ---------- Sozlamalar ----------
    "settings_title": "⚙️ <b>Sozlamalar</b>",
    "row_lang": "🌐 Til: <b>{value}</b>",
    "row_tz": "🌍 Vaqt zonasi: <b>{value}</b>",
    "row_now": "🕑 Hozirgi vaqtingiz: <b>{value}</b>",
    "row_nag": "🔁 Qat'iy rejim: <b>{value}</b>",
    "row_voice": "🗣 Ish nomini o'qib berish: <b>{value}</b>",
    "row_morning": "☀️ Ertalabki xulosa: <b>{value}</b>",
    "row_evening": "🌙 Kechki xulosa: <b>{value}</b>",
    "state": "Holati: <b>{value}</b>",
    "btn_lang": "🌐 Til / Язык / Language",
    "btn_alerts": "🔔 Eslatmalar",
    "btn_digests": "📊 Xulosalar",
    "alerts_title": "🔔 <b>Eslatmalar</b>",
    "digests_title": "📊 <b>Xulosalar</b>",
    "btn_tz": "🌍 Vaqt zonasi",
    "btn_nag_settings": "🔁 Qat'iy rejim",
    "btn_sound": "🔊 Budilnik ovozi",
    "btn_voice": "🗣 Ish nomini o'qib berish",
    "btn_morning": "☀️ Ertalabki xulosa",
    "btn_evening": "🌙 Kechki xulosa",
    "lang_changed": "✅ Endi o'zbekcha gaplashaman.",
    "ask_tz": "Vaqt zonangizni tanlang:",
    "timezones": {
        "Asia/Tashkent": "Toshkent", "Asia/Almaty": "Olmaota", "Asia/Dushanbe": "Dushanbe",
        "Asia/Bishkek": "Bishkek", "Europe/Moscow": "Moskva", "Europe/Istanbul": "Istanbul",
        "Asia/Dubai": "Dubay", "Asia/Seoul": "Seul",
    },
    "nag_value": "har {interval} daqiqada, {count} martagacha",
    "nag_about": (
        "🔁 <b>Qat'iy rejim</b>\n\n"
        "Ish vaqti kelganda javob bermasangiz, eslatmani takrorlayman. "
        "Istalgan tugmani bossangiz, to'xtayman."
    ),
    "nag_state_on": "Holati: <b>yoqilgan</b>, har {interval} daqiqada, {count} martagacha.",
    "nag_state_off": "Holati: <b>o'chirilgan</b>. Har bir eslatma faqat bir marta keladi.",
    "btn_nag_off": "🔕 O'chirish",
    "btn_nag_on": "🔁 Yoqish",
    "btn_minutes": "{n} daq",
    "btn_times": "{n} marta",

    "voices": {"madina": "👩 Madina", "sardor": "👨 Sardor"},
    "voice_about": (
        "🗣 <b>Ish nomini o'qib berish</b>\n\n"
        "Ish vaqti kelganda eslatma ovozli xabar bo'lib keladi va ish nomini ikki marta o'qiydi. "
        "Eshitish uchun ▶️ ni bosasiz."
    ),
    "voice_privacy": "<i>Yoqilsa, ish nomi ovozga aylantirish uchun Microsoft xizmatiga yuboriladi.</i>",
    "voice_choose": "🗣 <b>Qaysi ovoz o'qib bersin?</b>\n\nTanlang, darrov namuna yuboraman.",
    "voice_enabled": (
        "✅ <b>Yoqildi: {voice}</b>\n\n"
        "Vaqti kelganda ish nomini o'qib beraman: ▶️ ni bosib eshitasiz.\n"
        "O'chirish: <b>⚙️ Sozlamalar → 🔔 Eslatmalar → 🗣</b>"
    ),
    "voice_sample_title": "Dori ichish",
    "voice_sample": "👆 Namuna: eslatmalar shunday o'qiladi.",
    "voice_forbidden": (
        "⚠️ Telegram sozlamalaringizda ovozli xabarlar taqiqlangan, "
        "shuning uchun eslatmalar matn bo'lib keladi."
    ),

    "sounds": {
        "elise": "Elizaga (Betxoven)", "turk_marshi": "Turk marshi (Motsart)",
        "vilgelm_tell": "Vilgelm Tell (Rossini)", "betxoven_5": "5-simfoniya (Betxoven)",
        "big_ben": "Big Ben soati",
    },
    "sound_number": "{n}-ovoz",
    "sounds_sending": "Ovozlar yuborilyapti…",
    "sound_help": (
        "🔊 <b>Budilnik ovozi</b>\n\n"
        "👆 Yuqoridagi 5 ta ovozni eshitib ko'ring va bittasini tanlang. "
        "Uni faqat mening xabarlarimga qo'ysangiz, eslatmalar boshqa chatlardan ajralib turadi:\n\n"
        "<b>1.</b> Yoqqan ovoz xabarining menyusini oching:\n"
        "   • Android: xabarning bo'sh joyiga bir marta bosing\n"
        "   • iPhone: xabarni bosib turing\n"
        "   • Kompyuter: sichqonchaning o'ng tugmasini bosing\n"
        "<b>2.</b> Menyudan <b>Save for Notifications</b> ni tanlang.\n"
        "<b>3.</b> Telefonda chat tepasidagi bot nomini bosing → <b>Notifications</b> → "
        "<b>Customize</b> → <b>Sound</b>.\n"
        "<b>4.</b> Ro'yxatdan o'sha ovozni tanlang.\n\n"
        "<i>Tugma nomlari telefoningiz va Telegram tiliga qarab biroz farq qilishi mumkin. "
        "Telefon ovozsiz yoki «Bezovta qilmang» rejimida bo'lsa, ovoz chiqmaydi.</i>"
    ),

    "digest_about_morning": (
        "☀️ <b>Ertalabki xulosa</b>\n\n"
        "Har kuni kecha bajarilmay qolgan va bugun qilinadigan ishlar ro'yxatini yuboraman. "
        "Aytadigan gap bo'lmasa, bezovta qilmayman."
    ),
    "digest_about_evening": (
        "🌙 <b>Kechki xulosa</b>\n\n"
        "Har kuni kechqurun kun hisobotini yuboraman: nechta ish rejada edi, nechtasi bajarildi, "
        "nechtasi yo'q va ertaga nimalar bor. "
        "Aytadigan gap bo'lmasa, bezovta qilmayman."
    ),
    "digest_ask": "Soat nechida yuboray?",
    "digest_type": "⌨️ <b>Xulosa soat nechida kelsin?</b>\n\nYozing, masalan: <code>{example}</code>",
    "digest_not_understood": "🤔 Vaqtni tushunmadim. Masalan: <code>07:45</code> yoki <code>21:30</code>",
    "btn_digest_time": "⏰ Vaqtini o'zgartirish",

    # ---------- Xulosalar ----------
    "good_morning": "☀️ <b>Xayrli tong!</b>",
    "good_evening": "🌙 <b>Xayrli kech!</b>",
    "hello": "📅 <b>Salom!</b>",
    "and_more": "… va yana {n} ta",
    "missed_yesterday": "❌ <b>Kecha bajarilmay qoldi</b> ({n} ta):",
    "todo_today": "📅 <b>Bugun qilinadi</b> ({n} ta):",
    "nothing_today": "📅 Bugunga rejalashtirilgan ish yo'q.",
    "older_overdue": "⚠️ Undan oldingi kunlardan yana {n} ta ish bajarilmagan.",
    "day_result": "📊 <b>Bugungi natija</b>",
    "count_planned": "📌 Rejada edi: <b>{n} ta</b>",
    "count_done": "✅ Bajarildi: <b>{n} ta</b>",
    "count_missed": "❌ Bajarilmadi: <b>{n} ta</b>",
    "count_later": "⏳ Hali vaqti bor: <b>{n} ta</b>",
    "all_done": "Hammasini bajardingiz, barakalla! 👏",
    "nothing_was_planned": "Bugunga rejalashtirilgan ish yo'q edi.",
    "done_other_days": "➕ Boshqa kunlardagi {n} ta ishni ham bajardingiz.",
    "list_done": "✅ <b>Bajarilganlar:</b>",
    "list_missed": "❌ <b>Bajarilmaganlar:</b>",
    "list_later": "⏳ <b>Bugun yana bor:</b>",
    "list_tomorrow": "📅 <b>Ertaga</b> ({n} ta):",
    "nothing_tomorrow": "📅 Ertaga rejalashtirilgan ish yo'q.",

    # ---------- Telegram profili ----------
    "commands": {
        "new": "➕ Yangi ish", "tasks": "📋 Ishlarim", "today": "📅 Bugungi ishlar",
        "settings": "⚙️ Sozlamalar", "help": "📖 Yordam", "fikr": "💬 Fikr bildirish", "share": "📨 Do'stlarga ulashish", "cancel": "❌ Bekor qilish",
    },
    "task_moved": "✅ Ko'chirildi: <b>{title}</b>\n🕑 {when}",
    "reply_not_understood": "Vaqtni tushunmadim 🤔\nMasalan: <code>ertaga 9:00</code> yoki <code>30 daqiqadan keyin</code>",
    "btn_try": "🎯 Sinab ko'rish: 1 daqiqada eslatma",
    "demo_title": "Birinchi eslatmam 🎉",
    "demo_created": (
        "👌 1 daqiqadan keyin shu yerga eslatma keladi.\n\n"
        "Unda tugmalarni sinab ko'ring: ✅ Bajarildi yoki ⏰ keyinroq eslatish.\n"
        "Eslatmaga javob qilib <code>ertaga 9:00</code> deb yozsangiz, ish o'sha vaqtga ko'chadi."
    ),
    "feedback_ask": "💬 Taklif, muammo yoki fikringizni bitta xabarda yozing. Men uni bot egasiga yetkazaman.",
    "feedback_thanks": "🙏 Rahmat! Fikringiz yetkazildi.",
    "feedback_failed": "😔 Hozir yuborib bo'lmadi. Birozdan keyin qayta urinib ko'ring.",
    "btn_share": "📨 Ulashish",
    "share_pick": "📨 <b>{title}</b>\n\nKimga eslatmoqchisiz? Pastdagi tugmani bosing va chatni tanlang. U odam bitta tugma bilan shu ishni o'z eslatmalariga qo'shadi.",
    "btn_share_pick": "👤 Chatni tanlash",
    "share_task_title": "📌 {title}",
    "share_card_note": "👤 {name} sizga shu ishni eslatmoqchi. Pastdagi tugmani bossangiz, vaqti kelganda sizga ham eslataman.",
    "btn_remind_me_too": "🔔 Menga ham eslatilsin",
    "share_added": "✅ Eslatma qo'shildi. Vaqti kelganda sizga ham eslataman.",
    "share_expired": "😔 Bu ish topilmadi: u bajarilgan yoki o'chirilgan.",
    "share_own": "📌 Bu o'zingizning ishingiz, u allaqachon ro'yxatingizda bor.",
    "share_passed": "⌛ Bu ishning vaqti o'tib ketgan.",
    "share_already": "👌 Bu ish ro'yxatingizda allaqachon bor.",
    "share_accepted": "🤝 <b>{name}</b> eslatmani qabul qildi: <b>{title}</b>",
    "group_welcome": (
        "👋 Salom! Men shu guruhning umumiy ishlarini eslatib turaman.\n\n"
        "➕ Ish qo'shish: <code>/new Majlis ertaga 10:00</code>\n"
        "👤 Odamga topshirish: <code>/new @Vali Hisobot juma 17:00</code> yoki uning xabariga javob qilib /new\n"
        "📋 Ishlar ro'yxati: /tasks, bugungilari: /today\n"
        "↩️ Eslatmaga javob qilib yangi vaqt yozsangiz, ish o'sha vaqtga ko'chadi.\n"
        "⚙️ Til, vaqt zonasi va xulosalar: /settings\n\n"
        "Bot savol bersa, uning xabariga javob (reply) qilib yozing."
    ),
    "weekly_title": "📅 <b>Haftalik hisobot</b>",
    "weekly_done": "Bu hafta {total} ta ishdan {done} tasi bajarildi.",
    "weekly_better": "📈 O'tgan haftadan {n}% yaxshiroq",
    "weekly_worse": "📉 O'tgan haftadan {n}% pastroq",
    "weekly_great": "👏 Ajoyib hafta! Shunday davom eting.",
    "weekly_good": "💪 Yaxshi natija! Keyingi hafta yanada yaxshi bo'ladi.",
    "weekly_keep": "🙂 Hech qisi yo'q, yangi hafta yangi imkoniyat. Rejani kichikroq qilib ko'ring.",
    "assignee_line": "👤 Mas'ul: {who}",
    "assigned_notice": "📌 {who}, sizga yangi ish topshirildi:\n<b>{title}</b>\n🕑 {when}",
    "assigned_only": "Bu ish {who} zimmasida. Uni faqat o'zi yoki ishni bergan odam o'zgartira oladi.",
    "done_by": "👤 Bajardi: {who}",
    "assigned_dm": "⏰ <b>{group}</b> guruhidagi ishingiz vaqti keldi:\n\n📌 <b>{title}</b>\n🕑 {when}",
    "share_bot_text": "📨 Botni do'stlaringizga yuboring: pastdagi tugmani bosing va chatni tanlang.",
    "btn_share_bot": "📨 Do'stlarga ulashish",
    "share_bot_message": "⏰ Ishlarni vaqtida eslatadigan bot. Matn yoki ovoz bilan yozasiz, vaqti kelganda o'zi eslatadi!",
    "share_title": "📨 Botni yuborish",
    "btn_open_bot": "▶️ Botni ochish",
    "short_description": (  # 120 belgigacha
        "⏰ Ishlaringizni vaqtida eslataman. "
        "Nima va qachon qilishni yozing, qolganini menga qo'yib bering!\n"
        "👨‍💻 Muallif: zusdev.uz"
    ),
    "description": (  # 512 belgigacha
        "⏰ Ishlaringizni unutmaslik uchun eslatma bot.\n\n"
        "✍️ Shunchaki yozing: «Doktorga borish ertaga 14:30»\n"
        "🔄 Yoki: «Dori ichish har kuni 21:00»\n"
        "🎤 Yozish shart emas: ovozli xabar yuborsangiz ham tushunaman\n"
        "🔔 2 soat, 1 soat, 15 daqiqa oldin va aynan vaqtida eslataman\n"
        "✏️ Ishlarni tahrirlash, ro'yxat va bugungi rejalar\n"
        "🌐 O'zbekcha, ruscha, inglizcha\n\n"
        "🔒 Ishlaringiz faqat eslatma yuborish uchun saqlanadi.\n\n"
        "Boshlash uchun «Start» ni bosing 👇"
    ),
}
