"""Vaqt bilan ishlash.

Qoida: bazada hamma vaqt UTC da (tzinfo'siz) saqlanadi,
foydalanuvchiga esa uning vaqt zonasida ko'rsatiladi.
"""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

MONTHS = [
    "yanvar", "fevral", "mart", "aprel", "may", "iyun",
    "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr",
]
WEEKDAYS_SHORT = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"]


def utcnow() -> datetime:
    """Hozirgi vaqt, UTC, tzinfo'siz (bazaga yozish uchun)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def local_now(tz: str) -> datetime:
    return datetime.now(ZoneInfo(tz))


def to_utc(local_dt: datetime) -> datetime:
    """Foydalanuvchi vaqtini (aware) -> bazadagi UTC (naive)."""
    return local_dt.astimezone(timezone.utc).replace(tzinfo=None)


def to_local(utc_dt: datetime, tz: str) -> datetime:
    """Bazadagi UTC (naive) -> foydalanuvchi vaqti (aware)."""
    return utc_dt.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(tz))


def fmt_date(d: date, today: date) -> str:
    """'Bugun', 'Ertaga', '3-dekabr', '5-yanvar 2027'."""
    if d == today:
        return "Bugun"
    if d == today + timedelta(days=1):
        return "Ertaga"
    text = f"{d.day}-{MONTHS[d.month - 1]}"
    if d.year != today.year:
        text += f" {d.year}"
    return text


def fmt_dt(dt: datetime) -> str:
    """Aware datetime -> 'Ertaga, 14:30'."""
    today = datetime.now(dt.tzinfo).date()
    return f"{fmt_date(dt.date(), today)}, {dt:%H:%M}"


def human_offset(minutes: int) -> str:
    """1440 -> '1 kun', 90 -> '1 soat 30 daqiqa'."""
    days, rest = divmod(minutes, 1440)
    hours, mins = divmod(rest, 60)
    parts = []
    if days:
        parts.append(f"{days} kun")
    if hours:
        parts.append(f"{hours} soat")
    if mins:
        parts.append(f"{mins} daqiqa")
    return " ".join(parts) or "0 daqiqa"
