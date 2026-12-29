import calendar
from datetime import date, UTC
from urllib.parse import quote, urlencode

from aiogram.types import InlineKeyboardButton as Btn
from aiogram.types import InlineKeyboardMarkup

from bot.db.models import Task, User
from bot.keyboards.callbacks import (
    TRY_DEMO,
    CANCEL, NAG_TOGGLE, NOOP, OFFSETS_SAVE, TIME_BACK, TIME_MANUAL,
    CalCb, DateCb, DigestCb, DigestMenuCb, DoneCb, EditCb, LangCb, NagCb,
    OffsetCb, PageCb, RepeatCb, SettingsCb, TaskCb, TimeCb, TodayPageCb, TzCb,
    VoiceCb,
)
from bot.i18n import LANGUAGES, get_lang, t
from bot.utils import recurrence
from bot.utils.timeutils import human_offset

SNOOZES = {"snooze": 10, "snooze60": 60, "snooze1440": 1440}  # tugma -> daqiqa


def _cancel_btn() -> Btn:
    return Btn(text=t("btn_cancel"), callback_data=CANCEL)


def _kb(rows: list[list[Btn]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _chunks(items: list, size: int) -> list[list]:
    return [items[i:i + size] for i in range(0, len(items), size)]


# ---------- Yangi ish qo'shish ----------

def cancel_kb() -> InlineKeyboardMarkup:
    return _kb([[_cancel_btn()]])


def date_kb() -> InlineKeyboardMarkup:
    return _kb([
        [
            Btn(text=t("today"), callback_data=DateCb(value="today").pack()),
            Btn(text=t("tomorrow"), callback_data=DateCb(value="tomorrow").pack()),
            Btn(text=t("after_tomorrow"), callback_data=DateCb(value="after").pack()),
        ],
        [Btn(text=t("btn_other_date"), callback_data=DateCb(value="calendar").pack())],
        [_cancel_btn()],
    ])


def calendar_kb(year: int, month: int, today: date) -> InlineKeyboardMarkup:
    is_current = (year, month) == (today.year, today.month)
    prev_y, prev_m = (year, month - 1) if month > 1 else (year - 1, 12)
    next_y, next_m = (year, month + 1) if month < 12 else (year + 1, 1)

    rows = [[
        Btn(text="·", callback_data=NOOP) if is_current
        else Btn(text="◀️", callback_data=CalCb(action="nav", year=prev_y, month=prev_m).pack()),
        Btn(text=f"{t('months_title')[month - 1]} {year}", callback_data=NOOP),
        Btn(text="▶️", callback_data=CalCb(action="nav", year=next_y, month=next_m).pack()),
    ]]
    rows.append([Btn(text=w, callback_data=NOOP) for w in t("weekdays_short")])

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

    rows.append([Btn(text=t("btn_back"), callback_data=CalCb(action="back").pack()), _cancel_btn()])
    return _kb(rows)


def time_kb(presets: list[tuple[int, int]]) -> InlineKeyboardMarkup:
    buttons = [
        Btn(text=f"{h:02d}:{m:02d}", callback_data=TimeCb(hour=h, minute=m).pack())
        for h, m in presets
    ]
    return _kb(
        _chunks(buttons, 4)
        + [[Btn(text=t("btn_other_time"), callback_data=TIME_MANUAL)]]
        + [[_cancel_btn()]]
    )


def manual_time_kb() -> InlineKeyboardMarkup:
    return _kb([[Btn(text=t("btn_back"), callback_data=TIME_BACK), _cancel_btn()]])


def offset_label(minutes: int) -> str:
    if minutes == 0:
        return t("btn_offset_exact")
    return t("btn_offset_before", offset=human_offset(minutes))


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
            text=f"{'✅' if nag else '▫️'} {t('btn_nag')}",
            callback_data=NAG_TOGGLE,
        )])
    rule = recurrence.label(repeat)
    rows.append([Btn(
        text=t("btn_repeat", rule=rule[0].lower() + rule[1:]),
        callback_data=RepeatCb(value="menu").pack(),
    )])
    rows.append([Btn(text=t("btn_save"), callback_data=OFFSETS_SAVE), _cancel_btn()])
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
    return _kb(rows + [[Btn(text=t("btn_back"), callback_data=RepeatCb(value="back").pack())]])


# ---------- Ishlar ----------

def due_stamp(task: Task) -> int:
    return int(task.due_at.replace(tzinfo=UTC).timestamp())


def _done_btn(task: Task, due: int | None = None) -> Btn:
    data = (
        DoneCb(task_id=task.id, due=due_stamp(task) if due is None else due) if task.recurrence
        else TaskCb(action="done", task_id=task.id)
    )
    return Btn(text=t("btn_done"), callback_data=data.pack())


def _delete_btn(task: Task) -> Btn:
    return Btn(
        text=t("btn_delete_all" if task.recurrence else "btn_delete"),
        callback_data=TaskCb(action="delete", task_id=task.id).pack(),
    )


def task_card_kb(task: Task, back: bool = False) -> InlineKeyboardMarkup:
    task_id = task.id
    rows = [[_done_btn(task), _delete_btn(task)]]
    rows.append([
        Btn(text=t("btn_edit"), callback_data=EditCb(field="menu", task_id=task_id).pack()),
        Btn(text=t("btn_share"), callback_data=TaskCb(action="share", task_id=task_id).pack()),
    ])
    if back:
        rows.append([Btn(text=t("btn_to_list"), callback_data=PageCb(page=0).pack())])
    return _kb(rows)


def restore_kb(task_id: int) -> InlineKeyboardMarkup:
    return _kb([[Btn(text=t("btn_restore"), callback_data=TaskCb(action="restore", task_id=task_id).pack())]])


def edit_title_kb(current_title: str) -> InlineKeyboardMarkup:
    """Tugma bosilganda joriy nom xabar yozish maydoniga qo'yiladi (oldida @bot_username bilan)."""
    return _kb([
        [Btn(text=t("btn_edit_old_title"), switch_inline_query_current_chat=current_title)],
        [_cancel_btn()],
    ])


def edit_menu_kb(task_id: int, title: str) -> InlineKeyboardMarkup:
    def btn(text: str, field: str) -> Btn:
        return Btn(text=text, callback_data=EditCb(field=field, task_id=task_id).pack())

    return _kb([
        [
            # Bosilganda "@bot #<id> <nom>" yozish maydoniga qo'yiladi, foydalanuvchi tahrirlab yuboradi
            Btn(text=t("btn_edit_title"), switch_inline_query_current_chat=f"#{task_id} {title}"),
            btn(t("btn_edit_when"), "when"),
        ],
        [btn(t("btn_edit_offsets"), "offsets")],
        [Btn(text=t("btn_back"), callback_data=TaskCb(action="view", task_id=task_id).pack())],
    ])


def reminder_kb(task: Task, with_ack: bool = False, done_due: int | None = None) -> InlineKeyboardMarkup:
    task_id = task.id
    ack = [Btn(text=t("btn_ack"), callback_data=TaskCb(action="ack", task_id=task_id).pack())]
    snooze_labels = {"snooze": t("btn_snooze", n=10), "snooze60": t("btn_snooze_hour"), "snooze1440": t("btn_snooze_day")}
    return _kb([
        [_done_btn(task, done_due)],
        [Btn(text=label, callback_data=TaskCb(action=action, task_id=task_id).pack())
         for action, label in snooze_labels.items()],
        (ack if with_ack else [])
        + [_delete_btn(task)],
    ])


def tasks_list_kb(
    tasks: list[Task], start: int, page: int, pages: int, page_cb: type[PageCb | TodayPageCb] = PageCb
) -> InlineKeyboardMarkup:
    rows = []
    for i, task in enumerate(tasks, start=start):
        title = task.title if len(task.title) <= 30 else task.title[:29] + "…"
        rows.append([Btn(
            text=f"{i}. {title}",
            callback_data=TaskCb(action="view", task_id=task.id).pack(),
        )])

    if pages > 1:
        rows.append([
            Btn(text="◀️", callback_data=page_cb(page=page - 1).pack()) if page > 0
            else Btn(text="·", callback_data=NOOP),
            Btn(text=f"{page + 1}/{pages}", callback_data=NOOP),
            Btn(text="▶️", callback_data=page_cb(page=page + 1).pack()) if page < pages - 1
            else Btn(text="·", callback_data=NOOP),
        ])
    return _kb(rows)


# ---------- Sozlamalar ----------

NAG_INTERVALS = [2, 3, 5, 10]  # daqiqa
NAG_COUNTS = [3, 5, 10]


def _settings_back(section: str = "main") -> list[Btn]:
    return [Btn(text=t("btn_back"), callback_data=SettingsCb(section=section).pack())]


def _section_btn(text_key: str, section: str) -> Btn:
    return Btn(text=t(text_key), callback_data=SettingsCb(section=section).pack())


def settings_kb() -> InlineKeyboardMarkup:
    return _kb([
        [_section_btn("btn_lang", "lang")],
        [_section_btn("btn_tz", "tz")],
        [_section_btn("btn_alerts", "alerts"), _section_btn("btn_digests", "digests")],
    ])


def alerts_kb() -> InlineKeyboardMarkup:
    return _kb([
        [_section_btn("btn_nag_settings", "nag")],
        [_section_btn("btn_sound", "sound")],
        [_section_btn("btn_voice", "voice")],
        _settings_back(),
    ])


def digests_kb() -> InlineKeyboardMarkup:
    return _kb([
        [Btn(text=t("btn_morning"), callback_data=DigestMenuCb(kind="morning").pack())],
        [Btn(text=t("btn_evening"), callback_data=DigestMenuCb(kind="evening").pack())],
        _settings_back(),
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
        text=f"✅ ⌨️ {hour:02d}:{minute:02d}" if is_custom else t("btn_type_time"),
        callback_data=DigestMenuCb(kind=kind, typing=True).pack(),
    )
    rows = _chunks([*(option(h, f"{h:02d}:00") for h in DIGEST_HOURS[kind]), custom], 3)
    return _kb([*rows, [option(DIGEST_OFF, t("btn_off"))], _settings_back("digests")])


def digest_time_kb(kind: str) -> InlineKeyboardMarkup:
    return _kb([[Btn(text=t("btn_back"), callback_data=DigestMenuCb(kind=kind).pack())]])


def share_bot_btn(bot_username: str) -> Btn:
    """Telegram'ning o'z "Ulashish" oynasi: chat tanlanadi, matn tayyor, oddiy jo'natish tugmasi bilan."""
    link = "https://t.me/share/url?" + urlencode(
        {"url": f"https://t.me/{bot_username}", "text": t("share_bot_message")}, quote_via=quote,
    )
    return Btn(text=t("btn_share_bot"), url=link)


def digest_kb(kind: str, bot_username: str) -> InlineKeyboardMarkup:
    """Xulosa xabari ostidagi tugmalar."""
    return _kb([
        [
            Btn(text=t("menu_tasks"), callback_data=PageCb(page=0).pack()),
            Btn(text=t("btn_digest_time"), callback_data=DigestMenuCb(kind=kind).pack()),
        ],
        [share_bot_btn(bot_username)],
    ])


def voice_kb(user: User) -> InlineKeyboardMarkup:
    def option(name: str, label: str, active: bool) -> Btn:
        return Btn(text=("✅ " if active else "") + label, callback_data=VoiceCb(name=name).pack())

    return _kb([
        [option(name, label, user.voice == name) for name, label in t("voices").items()],
        [option("off", t("btn_off"), not user.voice)],
        _settings_back("alerts"),
    ])


def sound_tip_kb(with_voice: bool) -> InlineKeyboardMarkup:
    rows = [[Btn(text=t("btn_tip_sound"), callback_data=SettingsCb(section="sound").pack())]]
    if with_voice:
        rows.insert(0, [Btn(text=t("btn_tip_voice"), callback_data=SettingsCb(section="voice_on").pack())])
    rows.append([Btn(text=t("btn_not_needed"), callback_data=SettingsCb(section="nosound").pack())])
    return _kb(rows)


def voice_choice_kb(current: str) -> InlineKeyboardMarkup:
    """Taklifdagi ovoz tanlovi. Tanlangandan keyin ham qoladi: ikkalasini eshitib solishtirsa bo'ladi."""
    voices = [
        Btn(text=("✅ " if name == current else "") + label, callback_data=VoiceCb(name=name, tip=True).pack())
        for name, label in t("voices").items()
    ]
    last = (
        Btn(text=t("btn_tip_sound"), callback_data=SettingsCb(section="sound").pack()) if current
        else Btn(text=t("btn_not_needed"), callback_data=SettingsCb(section="nosound").pack())
    )
    return _kb([voices, [last]])


def nag_kb(user: User) -> InlineKeyboardMarkup:
    def option(field: str, value: int, current: int, label: str) -> Btn:
        return Btn(
            text=("✅ " if value == current else "") + label,
            callback_data=NagCb(field=field, value=value).pack(),
        )

    rows = [[Btn(
        text=t("btn_nag_off" if user.nag_enabled else "btn_nag_on"),
        callback_data=NagCb(field="enabled", value=int(not user.nag_enabled)).pack(),
    )]]
    if user.nag_enabled:
        rows.append([option("interval", v, user.nag_interval, t("btn_minutes", n=v)) for v in NAG_INTERVALS])
        rows.append([option("count", v, user.nag_count, t("btn_times", n=v)) for v in NAG_COUNTS])
    return _kb(rows + [_settings_back("alerts")])


def lang_kb(start: bool = False, demo: bool = False) -> InlineKeyboardMarkup:
    """start: /start ostidagi tanlov, unda "Orqaga" tugmasi kerak emas. demo: "Sinab ko'rish" tugmasi."""
    buttons = [
        Btn(text=("✅ " if code == get_lang() else "") + label, callback_data=LangCb(code=code, start=start).pack())
        for code, label in LANGUAGES.items()
    ]
    if start:
        return _kb([buttons] + ([[Btn(text=t("btn_try"), callback_data=TRY_DEMO)]] if demo else []))
    return _kb([*_chunks(buttons, 1), _settings_back()])


TIMEZONES = {  # zona -> (bayroq, UTC farqi), shahar nomlari locales/ da
    "Asia/Tashkent": ("🇺🇿", "UTC+5"),
    "Asia/Almaty": ("🇰🇿", "UTC+5"),
    "Asia/Dushanbe": ("🇹🇯", "UTC+5"),
    "Asia/Bishkek": ("🇰🇬", "UTC+6"),
    "Europe/Moscow": ("🇷🇺", "UTC+3"),
    "Europe/Istanbul": ("🇹🇷", "UTC+3"),
    "Asia/Dubai": ("🇦🇪", "UTC+4"),
    "Asia/Seoul": ("🇰🇷", "UTC+9"),
}


def timezone_label(tz: str) -> str:
    if tz not in TIMEZONES:
        return tz
    flag, shift = TIMEZONES[tz]
    return f"{flag} {t('timezones')[tz]} ({shift})"


def timezone_kb(current: str) -> InlineKeyboardMarkup:
    buttons = [
        Btn(text=("✅ " if tz == current else "") + timezone_label(tz), callback_data=TzCb(name=tz).pack())
        for tz in TIMEZONES
    ]
    return _kb(_chunks(buttons, 2) + [_settings_back()])
