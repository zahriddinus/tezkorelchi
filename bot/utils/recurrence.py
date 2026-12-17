"""Takrorlanuvchi ishlar qoidalari.

Qoida bazada matn bo'lib saqlanadi:
    ""            bir martalik ish
    "daily"       har kuni
    "weekly:0,2"  har hafta shu kunlarda (0 = dushanba)
    "monthly:31"  har oyning shu kunida (qisqa oyda oxirgi kuni)

Hisob foydalanuvchi vaqtida yuradi: yozgi/qishki vaqt almashsa ham soat o'zgarmaydi.
"""

import calendar
import re
from datetime import date, datetime, timedelta

from bot.utils.timeutils import to_local, to_utc

ONCE = ""
DAILY = "daily"
WORKDAYS = "weekly:0,1,2,3,4"

WEEKDAYS = ["dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba", "yakshanba"]

_DAY = "|".join(WEEKDAYS)
_REPEAT_RE = re.compile(
    rf"(?<!\w)(?:har|xar)\s+(?:"
    rf"(?P<daily>kuni|kun)"
    rf"|(?P<work>ish\s+kun(?:lar)?i)"
    rf"|(?:hafta(?:da|ning)?\s+)?(?P<days>(?:{_DAY})(?:(?:\s*,\s*|\s+va\s+|\s+)(?:har\s+)?(?:{_DAY}))*)(?:\s+kun(?:lar)?i)?"
    rf"|(?P<week>hafta(?:da)?)"
    rf"|oy(?:ning|da)?(?:\s+(?P<mday>3[01]|[12]\d|0?[1-9])(?![\d:.])(?:\s*-?\s*(?:kuni|sanasida|sanasi|sanada|sana))?)?(?P<month>)"
    rf")(?!\w)",
    re.IGNORECASE,
)


def weekly(*days: int) -> str:
    return "weekly:" + ",".join(str(d) for d in sorted(set(days)))


def monthly(day: int) -> str:
    return f"monthly:{day}"


def _weekly_days(rule: str) -> list[int]:
    return [int(d) for d in rule.split(":")[1].split(",")]


def matches(rule: str, day: date) -> bool:
    """Shu kun qoidaga to'g'ri keladimi."""
    if rule.startswith("weekly:"):
        return day.weekday() in _weekly_days(rule)
    if rule.startswith("monthly:"):
        last = calendar.monthrange(day.year, day.month)[1]
        return day.day == min(int(rule.split(":")[1]), last)
    return True


def first_day(rule: str, start: date) -> date:
    """start yoki undan keyingi, qoidaga mos birinchi kun."""
    while not matches(rule, start):
        start += timedelta(days=1)
    return start


def move_to(rule: str, day: date) -> str:
    """Foydalanuvchi boshqa sanani tanladi: haftalik/oylik qoidani shu kunga ko'chiradi."""
    if matches(rule, day):
        return rule
    if rule.startswith("monthly:"):
        return monthly(day.day)
    if len(_weekly_days(rule)) == 1:
        return weekly(day.weekday())
    return rule  # bir nechta kunli qoida saqlanadi, sana esa first_day() bilan suriladi


def first_due(rule: str, due: datetime, now: datetime) -> datetime:
    """Qoidaga mos va hali o'tmagan birinchi vaqt (aware, foydalanuvchi zonasida)."""
    while due <= now or not matches(rule, due.date()):
        due += timedelta(days=1)  # bir xil zonada qo'shilganda soat o'zgarmaydi
    return due


def next_due_utc(rule: str, due_utc: datetime, tz: str, after_utc: datetime) -> datetime:
    """due_utc dan keyingi va after_utc dan kech bo'lgan navbatdagi vaqt (UTC, naive)."""
    local = to_local(due_utc, tz)
    while True:
        local += timedelta(days=1)
        if matches(rule, local.date()) and to_utc(local) > after_utc:
            return to_utc(local)


def label(rule: str) -> str:
    if rule == DAILY:
        return "Har kuni"
    if rule == WORKDAYS:
        return "Ish kunlari (Du–Ju)"
    if rule.startswith("weekly:"):
        return "Har " + ", ".join(WEEKDAYS[d] for d in _weekly_days(rule))
    if rule.startswith("monthly:"):
        return f"Har oyning {rule.split(':')[1]}-kuni"
    return "Bir marta"


def extract(text: str, today: date) -> tuple[str, str]:
    """'Dori ichish har kuni 21:00' -> ('Dori ichish 21:00', 'daily'). Topilmasa (text, "")."""
    match = _REPEAT_RE.search(text)
    if not match:
        return text, ONCE

    rest = re.sub(r"\s+", " ", f"{text[:match.start()]} {text[match.end():]}").strip(" ,")
    if match["daily"]:
        rule = DAILY
    elif match["work"]:
        rule = WORKDAYS
    elif match["days"]:
        names = re.findall(rf"(?<!\w)(?:{_DAY})(?!\w)", match["days"].lower())
        rule = weekly(*(WEEKDAYS.index(n) for n in names))
    elif match["week"]:
        rule = weekly(today.weekday())
    else:
        rule = monthly(int(match["mday"] or today.day))
    return rest, rule
