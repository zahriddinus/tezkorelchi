import calendar
from datetime import date, UTC

from aiogram.types import InlineKeyboardButton as Btn
from aiogram.types import InlineKeyboardMarkup

from bot.db.models import Task, User
from bot.keyboards.callbacks import (
    CANCEL, NAG_TOGGLE, NOOP, OFFSETS_SAVE, TIME_BACK, TIME_MANUAL,
    CalCb, DateCb, DigestCb, DigestMenuCb, DoneCb, EditCb, NagCb, OffsetCb, PageCb, RepeatCb, SettingsCb, TaskCb, TimeCb, TzCb,
    VoiceCb,
)
from bot.services.tts import VOICES
from bot.utils import recurrence
from bot.utils.timeutils import MONTHS, WEEKDAYS_SHORT, human_offset

SNOOZE_MINUTES = 10

CANCEL_BTN = Btn(text="❌ Bekor qilish", callback_data=CANCEL)


def _kb(rows: list[list[Btn]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _chunks(items: list, size: int) -> list[list]:
    return [items[i:i + size] for i in range(0, len(items), size)]


# ---------- Yangi ish qo'shish ----------

def cancel_kb() -> InlineKeyboardMarkup:
    return _kb([[CANCEL_BTN]])


def date_kb() -> InlineKeyboardMarkup:
    return _kb([
        [
            Btn(text="Bugun", callback_data=DateCb(value="today").pack()),
            Btn(text="Ertaga", callback_data=DateCb(value="tomorrow").pack()),
            Btn(text="Indinga", callback_data=DateCb(value="after").pack()),
        ],
        [Btn(text="📅 Boshqa sana", callback_data=DateCb(value="calendar").pack())],
        [CANCEL_BTN],
    ])


def calendar_kb(year: int, month: int, today: date) -> InlineKeyboardMarkup:
    is_current = (year, month) == (today.year, today.month)
    prev_y, prev_m = (year, month - 1) if month > 1 else (year - 1, 12)
    next_y, next_m = (year, month + 1) if month < 12 else (year + 1, 1)

    rows = [[
        Btn(text="·", callback_data=NOOP) if is_current
        else Btn(text="◀️", callback_data=CalCb(action="nav", year=prev_y, month=prev_m).pack()),
        Btn(text=f"{MONTHS[month - 1].capitalize()} {year}", callback_data=NOOP),
        Btn(text="▶️", callback_data=CalCb(action="nav", year=next_y, month=next_m).pack()),
    ]]
    rows.append([Btn(text=w, callback_data=NOOP) for w in WEEKDAYS_SHORT])

    for week in calendar.monthcalendar(year, month):
        row = []
        for day in week:
            if day == 0 or date(year, month, day) < today:
                row.append(Btn(text="·", callback_data=NOOP))
            else:
                row.append(Btn(
                    text=str(day),
                    callback_data=CalCb(action="day", year=year, month=month, day=day).pack(),
                ))
        rows.append(row)

    rows.append([Btn(text="⬅️ Orqaga", callback_data=CalCb(action="back").pack()), CANCEL_BTN])
    return _kb(rows)


def time_kb(presets: list[tuple[int, int]]) -> InlineKeyboardMarkup:
    buttons = [
        Btn(text=f"{h:02d}:{m:02d}", callback_data=TimeCb(hour=h, minute=m).pack())
        for h, m in presets
    ]
    return _kb(
        _chunks(buttons, 4)
        + [[Btn(text="⌨️ Boshqa vaqt kiritish", callback_data=TIME_MANUAL)]]
        + [[CANCEL_BTN]]
    )


def manual_time_kb() -> InlineKeyboardMarkup:
    return _kb([[Btn(text="⬅️ Orqaga", callback_data=TIME_BACK), CANCEL_BTN]])


def offset_label(minutes: int) -> str:
    return "Aynan vaqtida" if minutes == 0 else f"{human_offset(minutes)} oldin"


def offsets_kb(
    available: list[int], selected: set[int], nag: bool | None, repeat: str
) -> InlineKeyboardMarkup:
    """nag=None bo'lsa "takrorla" tugmasi ko'rsatilmaydi."""
    buttons = [
        Btn(
            text=f"{'✅' if m in selected else '▫️'} {offset_label(m)}",
            callback_data=OffsetCb(minutes=m).pack(),
        )
        for m in available
    ]
    rows = _chunks(buttons, 2)
    if nag is not None:
        rows.append([Btn(
            text=f"{'✅' if nag else '▫️'} 🔁 Javob bermagunimcha takrorla",
            callback_data=NAG_TOGGLE,
        )])
    rows.append([Btn(
        text=f"🔄 Takrorlanish: {recurrence.label(repeat).lower()}",
        callback_data=RepeatCb(value="menu").pack(),
    )])
    rows.append([Btn(text="💾 Saqlash", callback_data=OFFSETS_SAVE), CANCEL_BTN])
    return _kb(rows)


def repeat_options(day: date) -> dict[str, str]:
    """Tugma qiymati -> qoida. Haftalik va oylik qoida tanlangan sanaga bog'lanadi."""
    return {
        "once": recurrence.ONCE,
        "daily": recurrence.DAILY,
        "work": recurrence.WORKDAYS,
        "weekly": recurrence.weekly(day.weekday()),
        "monthly": recurrence.monthly(day.day),
    }


def repeat_kb(current: str, day: date) -> InlineKeyboardMarkup:
    rows = [
        [Btn(
            text=("✅ " if rule == current else "") + recurrence.label(rule),
            callback_data=RepeatCb(value=value).pack(),
        )]
        for value, rule in repeat_options(day).items()
    ]
    return _kb(rows + [[Btn(text="⬅️ Orqaga", callback_data=RepeatCb(value="back").pack())]])


# ---------- Ishlar ----------

def due_stamp(task: Task) -> int:
    return int(task.due_at.replace(tzinfo=UTC).timestamp())


def _done_btn(task: Task, due: int | None = None) -> Btn:
    data = (
        DoneCb(task_id=task.id, due=due_stamp(task) if due is None else due) if task.recurrence
        else TaskCb(action="done", task_id=task.id)
    )
    return Btn(text="✅ Bajarildi", callback_data=data.pack())


def _delete_btn(task: Task) -> Btn:
    return Btn(
        text="🗑 Butunlay o'chirish" if task.recurrence else "🗑 O'chirish",
        callback_data=TaskCb(action="delete", task_id=task.id).pack(),
    )


def task_card_kb(task: Task, back: bool = False) -> InlineKeyboardMarkup:
    task_id = task.id
    rows = [[_done_btn(task), _delete_btn(task)]]
    rows.append([Btn(text="✏️ Tahrirlash", callback_data=EditCb(field="menu", task_id=task_id).pack())])
    if back:
        rows.append([Btn(text="⬅️ Ro'yxatga", callback_data=PageCb(page=0).pack())])
    return _kb(rows)


def edit_title_kb(current_title: str) -> InlineKeyboardMarkup:
    """Tugma bosilganda joriy nom xabar yozish maydoniga qo'yiladi (oldida @bot_username bilan)."""
    return _kb([
        [Btn(text="✏️ Eski nomni tahrirlash", switch_inline_query_current_chat=current_title)],
        [CANCEL_BTN],
    ])


def edit_menu_kb(task_id: int, title: str) -> InlineKeyboardMarkup:
    def btn(text: str, field: str) -> Btn:
        return Btn(text=text, callback_data=EditCb(field=field, task_id=task_id).pack())

    return _kb([
        [
            # Bosilganda "@bot #<id> <nom>" yozish maydoniga qo'yiladi, foydalanuvchi tahrirlab yuboradi
            Btn(text="📝 Nomini", switch_inline_query_current_chat=f"#{task_id} {title}"),
            btn("🕑 Sana va vaqtni", "when"),
        ],
        [btn("🔔 Eslatmalarni", "offsets")],
        [Btn(text="⬅️ Orqaga", callback_data=TaskCb(action="view", task_id=task_id).pack())],
    ])


def reminder_kb(task: Task, with_ack: bool = False, done_due: int | None = None) -> InlineKeyboardMarkup:
    task_id = task.id
    ack = [Btn(text="👌 Ko'rdim", callback_data=TaskCb(action="ack", task_id=task_id).pack())]
    return _kb([
        [
            _done_btn(task, done_due),
            Btn(
                text=f"⏰ {SNOOZE_MINUTES} daq keyin",
                callback_data=TaskCb(action="snooze", task_id=task_id).pack(),
            ),
        ],
        (ack if with_ack else [])
        + [_delete_btn(task)],
    ])


def tasks_list_kb(tasks: list[Task], start: int, page: int, pages: int) -> InlineKeyboardMarkup:
    rows = []
    for i, task in enumerate(tasks, start=start):
        title = task.title if len(task.title) <= 30 else task.title[:29] + "…"
        rows.append([Btn(
            text=f"{i}. {title}",
            callback_data=TaskCb(action="view", task_id=task.id).pack(),
        )])

    if pages > 1:
        rows.append([
            Btn(text="◀️", callback_data=PageCb(page=page - 1).pack()) if page > 0
            else Btn(text="·", callback_data=NOOP),
            Btn(text=f"{page + 1}/{pages}", callback_data=NOOP),
            Btn(text="▶️", callback_data=PageCb(page=page + 1).pack()) if page < pages - 1
            else Btn(text="·", callback_data=NOOP),
        ])
    return _kb(rows)


# ---------- Sozlamalar ----------

NAG_INTERVALS = [2, 3, 5, 10]  # daqiqa
NAG_COUNTS = [3, 5, 10]
SETTINGS_BACK = [Btn(text="⬅️ Orqaga", callback_data=SettingsCb(section="main").pack())]


def settings_kb() -> InlineKeyboardMarkup:
    return _kb([
        [Btn(text="🌍 Vaqt zonasi", callback_data=SettingsCb(section="tz").pack())],
        [Btn(text="🔁 Qat'iy rejim", callback_data=SettingsCb(section="nag").pack())],
        [Btn(text="🔊 Budilnik ovozi", callback_data=SettingsCb(section="sound").pack())],
        [Btn(text="🗣 Ish nomini o'qib berish", callback_data=SettingsCb(section="voice").pack())],
        [
            Btn(text="☀️ Ertalabki xulosa", callback_data=DigestMenuCb(kind="morning").pack()),
            Btn(text="🌙 Kechki xulosa", callback_data=DigestMenuCb(kind="evening").pack()),
        ],
    ])


DIGEST_HOURS = {"morning": [6, 7, 8, 9, 10], "evening": [19, 20, 21, 22, 23]}
DIGEST_OFF = -1


def digest_settings_kb(kind: str, hour: int, minute: int) -> InlineKeyboardMarkup:
    """hour, minute: hozir tanlangan vaqt."""
    def option(value: int, label: str) -> Btn:
        return Btn(
            text=("✅ " if (value, 0) == (hour, minute) else "") + label,
            callback_data=DigestCb(kind=kind, hour=value).pack(),
        )

    is_custom = hour != DIGEST_OFF and (minute or hour not in DIGEST_HOURS[kind])
    custom = Btn(
        text=f"✅ ⌨️ {hour:02d}:{minute:02d}" if is_custom else "⌨️ O'zim kiritaman",
        callback_data=DigestMenuCb(kind=kind, typing=True).pack(),
    )
    rows = _chunks([*(option(h, f"{h:02d}:00") for h in DIGEST_HOURS[kind]), custom], 3)
    return _kb([*rows, [option(DIGEST_OFF, "🔕 O'chirilgan")], SETTINGS_BACK])


def digest_time_kb(kind: str) -> InlineKeyboardMarkup:
    return _kb([[Btn(text="⬅️ Orqaga", callback_data=DigestMenuCb(kind=kind).pack())]])


def digest_kb(kind: str) -> InlineKeyboardMarkup:
    """Xulosa xabari ostidagi tugmalar."""
    return _kb([[
        Btn(text="📋 Ishlarim", callback_data=PageCb(page=0).pack()),
        Btn(text="⏰ Vaqtini o'zgartirish", callback_data=DigestMenuCb(kind=kind).pack()),
    ]])


def voice_kb(user: User) -> InlineKeyboardMarkup:
    def option(name: str, label: str, active: bool) -> Btn:
        return Btn(text=("✅ " if active else "") + label, callback_data=VoiceCb(name=name).pack())

    return _kb([
        [option(name, label, user.voice == name) for name, (_, label) in VOICES.items()],
        [option("off", "🔕 O'chirilgan", not user.voice)],
        SETTINGS_BACK,
    ])


def sound_tip_kb(with_voice: bool) -> InlineKeyboardMarkup:
    rows = [[Btn(text="🔊 Budilnik ohangini o'rnatish", callback_data=SettingsCb(section="sound").pack())]]
    if with_voice:
        rows.insert(0, [Btn(text="🗣 Ish nomini o'qib bersin", callback_data=SettingsCb(section="voice_on").pack())])
    rows.append([Btn(text="Kerak emas", callback_data=SettingsCb(section="nosound").pack())])
    return _kb(rows)


def voice_choice_kb(current: str) -> InlineKeyboardMarkup:
    """Taklifdagi ovoz tanlovi. Tanlangandan keyin ham qoladi: ikkalasini eshitib solishtirsa bo'ladi."""
    voices = [
        Btn(text=("✅ " if name == current else "") + label, callback_data=VoiceCb(name=name, tip=True).pack())
        for name, (_, label) in VOICES.items()
    ]
    last = (
        Btn(text="🔊 Budilnik ohangini o'rnatish", callback_data=SettingsCb(section="sound").pack()) if current
        else Btn(text="Kerak emas", callback_data=SettingsCb(section="nosound").pack())
    )
    return _kb([voices, [last]])


def nag_kb(user: User) -> InlineKeyboardMarkup:
    def option(field: str, value: int, current: int, label: str) -> Btn:
        return Btn(
            text=("✅ " if value == current else "") + label,
            callback_data=NagCb(field=field, value=value).pack(),
        )

    rows = [[Btn(
        text="🔕 O'chirish" if user.nag_enabled else "🔁 Yoqish",
        callback_data=NagCb(field="enabled", value=int(not user.nag_enabled)).pack(),
    )]]
    if user.nag_enabled:
        rows.append([option("interval", v, user.nag_interval, f"{v} daq") for v in NAG_INTERVALS])
        rows.append([option("count", v, user.nag_count, f"{v} marta") for v in NAG_COUNTS])
    return _kb(rows + [SETTINGS_BACK])


TIMEZONES: list[tuple[str, str]] = [
    ("Asia/Tashkent", "🇺🇿 Toshkent (UTC+5)"),
    ("Asia/Almaty", "🇰🇿 Olmaota (UTC+5)"),
    ("Asia/Dushanbe", "🇹🇯 Dushanbe (UTC+5)"),
    ("Asia/Bishkek", "🇰🇬 Bishkek (UTC+6)"),
    ("Europe/Moscow", "🇷🇺 Moskva (UTC+3)"),
    ("Europe/Istanbul", "🇹🇷 Istanbul (UTC+3)"),
    ("Asia/Dubai", "🇦🇪 Dubay (UTC+4)"),
    ("Asia/Seoul", "🇰🇷 Seul (UTC+9)"),
]


def timezone_label(tz: str) -> str:
    return dict(TIMEZONES).get(tz, tz)


def timezone_kb(current: str) -> InlineKeyboardMarkup:
    buttons = [
        Btn(text=("✅ " if tz == current else "") + label, callback_data=TzCb(name=tz).pack())
        for tz, label in TIMEZONES
    ]
    return _kb(_chunks(buttons, 2) + [SETTINGS_BACK])
