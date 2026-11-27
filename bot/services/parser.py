"""Matndan sana va vaqtni ajratib olish.

Tushunadigan formatlar:
    Doktorga borish 14:30
    Doktorga borish ertaga 14:30
    Majlis 28.11 10:00
    Majlis 28.11.2026 soat 10:00
    Uyga borish ertaga 22:30 da
"""

import re
from datetime import date, datetime, timedelta

TIME_PART = r"(?P<h>[01]?\d|2[0-3])[:.](?P<m>[0-5]\d)"
DATE_PART = r"bugun|ertaga|indinga|\d{1,2}[./-]\d{1,2}(?:[./-]\d{2,4})?"

# Alohida vaqt kiritilganda: "14:30", "14.30", "14 30", "1430", "9:05", "18"
TIME_RE = re.compile(r"^(?:soat\s*)?(?P<h>\d{1,2})(?:\s*[:.,\s-]?\s*(?P<m>\d{2}))?$", re.IGNORECASE)
QUICK_RE = re.compile(
    rf"^(?P<title>.+?)\s+(?:(?P<date>{DATE_PART})\s+)?(?:soat\s+)?{TIME_PART}(?:\s*(?:da|ga))?$",
    re.IGNORECASE,
)

WORD_DAYS = {"bugun": 0, "ertaga": 1, "indinga": 2}


def parse_time(text: str) -> tuple[int, int] | None:
    """'14:30' -> (14, 30), '18' -> (18, 0). Noto'g'ri bo'lsa None."""
    match = TIME_RE.match(text.strip())
    if not match:
        return None
    hour, minute = int(match["h"]), int(match["m"] or 0)
    if hour > 23 or minute > 59:
        return None
    return hour, minute


def parse_date(text: str, today: date) -> date | None:
    """'ertaga' / '28.11' / '28.11.2026' -> date."""
    token = text.strip().lower()
    if token in WORD_DAYS:
        return today + timedelta(days=WORD_DAYS[token])

    parts = re.split(r"[./-]", token)
    if len(parts) not in (2, 3) or not all(p.isdigit() for p in parts):
        return None

    day, month = int(parts[0]), int(parts[1])
    try:
        if len(parts) == 3:
            year = int(parts[2])
            if year < 100:
                year += 2000
            return date(year, month, day)

        result = date(today.year, month, day)
        if result < today:  # yil ko'rsatilmagan va sana o'tib ketgan -> keyingi yil
            result = date(today.year + 1, month, day)
        return result
    except ValueError:  # masalan 31.02
        return None


def parse_quick(text: str, now: datetime) -> tuple[str, datetime] | None:
    """'Doktorga borish ertaga 14:30' -> ('Doktorga borish', datetime).

    `now` foydalanuvchi vaqt zonasidagi aware datetime.
    Sana ko'rsatilmasa: vaqt hali o'tmagan bo'lsa bugun, aks holda ertaga.
    """
    match = QUICK_RE.match(text.strip())
    if not match:
        return None

    title = match["title"].strip()
    if not title:
        return None

    hour, minute = int(match["h"]), int(match["m"])

    if match["date"]:
        day = parse_date(match["date"], now.date())
        if day is None:
            return None
        due = now.replace(year=day.year, month=day.month, day=day.day,
                          hour=hour, minute=minute, second=0, microsecond=0)
    else:
        due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if due <= now:
            due += timedelta(days=1)

    return title, due
