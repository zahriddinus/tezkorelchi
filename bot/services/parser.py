"""Oddiy gapdan ish nomi, sana, vaqt va takrorlanishni ajratib olish.

Tushunadigan gaplar (to'liq ro'yxat: tests/test_parser.py):
    Majlis ertaga 14:30                 Ertaga 14:30 da majlis
    Majlis dushanba soat 3 da           Tug'ilgan kun 25-dekabr 10:00
    Choy ichish 30 daqiqadan keyin      Dori ichish har kuni 8:00 va 20:00

Qanday ishlaydi: matn lotincha kichik harfga o'giriladi, undan sana va vaqt bo'laklari birma-bir
topilib, o'chirib boriladi. Asl matnda nima qolsa, shu ish nomi bo'ladi.

Qoida: shubhali holatda taxmin qilinmaydi. Sana yoki vaqt topilmasa, bot foydalanuvchidan so'raydi.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from bot.utils import recurrence
from bot.utils.latin import normalize

MAX_TIMES = 6  # bitta gapda: "har kuni 8:00, 14:00 va 20:00"

_BLANK = "\x00"  # topilgan bo'lak o'rniga qo'yiladi: uzunlik saqlanadi, so'z chegarasi bo'ladi

DAY_WORDS = {
    "bugun": 0, "ertaga": 1, "indinga": 2, "indin": 2,
    "segodnya": 0, "zavtra": 1, "poslezavtra": 2,  # сегодня, завтра, послезавтра
}
MONTHS = {
    "yanvar": 1, "fevral": 2, "mart": 3, "aprel": 4, "may": 5, "iyun": 6, "iyul": 7, "avgust": 8,
    "sentabr": 9, "sentyabr": 9, "oktabr": 10, "oktyabr": 10, "noyabr": 11, "dekabr": 12,
}
NUMBERS = {
    "bir yarim": 1.5, "yarim": 0.5, "bir": 1, "ikki": 2, "uch": 3, "to'rt": 4, "besh": 5,
    "olti": 6, "yetti": 7, "sakkiz": 8, "to'qqiz": 9, "o'n besh": 15, "o'n": 10,
    "yigirma": 20, "o'ttiz": 30, "qirq": 40,
}
UNIT_MINUTES = {"daqiqa": 1, "daq": 1, "minut": 1, "min": 1, "soat": 60, "kun": 1440, "hafta": 10080}

# Kun qismi -> "soat 8" ni 24 soatlik vaqtga o'girish uchun
MORNING, DAYTIME, EVENING, NIGHT = "morning", "daytime", "evening", "night"
PERIODS = {
    "ertalab": MORNING, "tongda": MORNING, "tushdan keyin": DAYTIME, "kunduzi": DAYTIME,
    "kechqurun": EVENING, "kechki payt": EVENING, "kechasi": NIGHT, "tunda": NIGHT,
}


def _any(words) -> str:
    return "|".join(sorted(map(re.escape, words), key=len, reverse=True))


_AMOUNT = rf"(?:\d{{1,3}}|{_any(NUMBERS)})"
_UNIT = _any(UNIT_MINUTES)
_CLOCK = r"(?:[01]?\d|2[0-3])[:.][0-5]\d"
_AT = r"(?:\s*-?\s*(?:gacha|dan|da|ga)(?!\w))?"  # "14:30 da", "14:30ga"

RELATIVE_RE = re.compile(
    rf"(?<!\w)(?P<a1>{_AMOUNT})\s*(?P<u1>{_UNIT})(?:\s+(?P<a2>{_AMOUNT})\s*(?P<u2>{_UNIT}))?"
    rf"(?:dan)?\s+(?:keyin|so'ng)(?!\w)"
)
DAY_WORD_RE = re.compile(rf"(?<!\w)(?P<word>{_any(DAY_WORDS)})(?!\w)")
NEXT_WEEK_RE = re.compile(r"(?<!\w)(?:kelasi|keyingi)\s+hafta(?:da|ning)?(?!\w)")
WEEKDAY_RE = re.compile(
    rf"(?<!\w)(?:(?P<next>kelasi|keyingi)\s+|(?:shu|bu)\s+)?(?P<name>{_any(recurrence.WEEKDAYS)})"
    rf"(?:gacha|da|ga)?(?:\s+kuni(?:gacha|da|ga)?)?(?!\w)"
)
_DATE_TAIL = r"(?:gacha|da|ga)?(?:\s+kuni)?"
MONTH_RE = re.compile(
    rf"(?<![\w.:])(?:(?P<d1>\d{{1,2}})\s*-?\s*(?:(?:i?nchi|chi)\s+)?(?P<m1>{_any(MONTHS)})"
    rf"|(?P<m2>{_any(MONTHS)})(?:ning)?\s+(?P<d2>\d{{1,2}})(?![\d:.])(?:\s*-?\s*(?:sanasi|kuni))?)"
    rf"{_DATE_TAIL}(?:\s+(?P<y>20\d\d)(?:\s*-?\s*yil(?:da)?)?(?![\d:]))?(?!\w)"
)
MONTH_DAY_RE = re.compile(r"(?<![\w.:-])(?P<d>\d{1,2})\s*(?:-\s*(?:kuni|sana(?:da|si)?)|\s+sanada)(?!\w)")
# "28.11", "28.11.2026". "2.5 litr", "1/2 tabletka" sana emas, shuning uchun atrofiga ham qaraladi
NUMERIC_DATE_RE = re.compile(
    rf"(?<![\w.:/-])(?P<d>\d{{1,2}})(?P<sep>[./-])(?P<m>\d{{1,2}})(?:(?P=sep)(?P<y>\d{{4}}|\d{{2}}))?(?![\w:/-])"
    rf"(?!\.\d)(?P<tail>\s*-?\s*(?:gacha|kuni|da|ga)(?!\w))?(?P<before_time>(?=\s+(?:soat\s+)?{_CLOCK}))?"
)
# Vaqt oralig'i: boshlanishi olinadi, matn esa ish nomida qoladi ("Majlis 10:00-12:00")
RANGE_RE = re.compile(
    rf"(?<![\w.:])(?:soat\s+)?(?P<start>{_CLOCK})(?:\s*[-–—]\s*|\s*dan\s+){_CLOCK}(?:\s*gacha)?(?![\w:])"
)
CLOCK_RE = re.compile(rf"(?<![\w.:])(?:soat\s+)?(?P<clock>{_CLOCK})(?![\d:]|\.\d){_AT}(?!\w)")
_COUNTED = r"(?!\s*(?:ta|dona|kishi|nafar|marta)(?!\w))"  # "soat 2 ta" = ikkita soat
HOUR_RE = re.compile(
    rf"(?<!\w)soat\s+(?P<h>\d{{1,2}})(?![\d:.])(?P<half>\s+yarim(?:da|ga)?)?{_COUNTED}{_AT}(?!\w)"
)
# "soat" so'zisiz: faqat "8 da" yoki "ertalab 8"
BARE_HOUR_RE = re.compile(
    rf"(?<![\w.:-])(?:(?P<period>{_any(PERIODS)})\s+(?P<h1>\d{{1,2}})(?![\d:.])(?P<half>\s+yarim(?:da)?)?{_COUNTED}{_AT}"
    rf"|(?P<h2>\d{{1,2}})\s*(?:larda|da))(?!\w)"
)
PERIOD_RE = re.compile(rf"(?<!\w)(?P<period>{_any(PERIODS)})(?!\w)")
JOIN_RE = re.compile(r"[\s\x00]*(?:,|va|hamda|&)[\s\x00]*")

PLAIN_DATE_RE = re.compile(r"(?P<d>\d{1,2})[./-](?P<m>\d{1,2})(?:[./-](?P<y>\d{4}|\d{2}))?")
# Faqat raqam bilan yozilgan vaqt: "14:30", "14.30", "14 30", "1430", "18"
PLAIN_TIME_RE = re.compile(r"^(?P<h>\d{1,2})(?:\s*[:.,\s-]?\s*(?P<m>\d{2}))?$")


class BadDateError(ValueError):
    """Sana yozilgan, lekin bunday kun yo'q (31-fevral) yoki ikkita har xil sana yozilgan."""


@dataclass
class ParsedTask:
    title: str
    dues: list[datetime] = field(default_factory=list)  # bir nechta vaqt yozilgan bo'lsa, har biri
    day: date | None = None  # sana bor, lekin vaqt yo'q
    repeat: str = recurrence.ONCE


class _Scanner:
    """Matndan bo'laklarni topadi va topilganini o'chirib boradi."""

    def __init__(self, text: str) -> None:
        self.original = text
        self.text, self.origin = normalize(text)

    def blank(self, start: int, end: int) -> None:
        self.text = self.text[:start] + _BLANK * (end - start) + self.text[end:]

    def take(self, pattern: re.Pattern, accept: Callable[[re.Match], bool] = bool) -> list[re.Match]:
        matches = [m for m in pattern.finditer(self.text) if accept(m)]
        for m in matches:
            self.blank(m.start(), m.end())
        return matches

    def title(self) -> str:
        removed = {self.origin[i] for i, char in enumerate(self.text) if char == _BLANK}
        for i in sorted(set(range(len(self.original))) - set(self.origin)):  # "ь": lotinchada belgisi yo'q
            if i - 1 in removed:
                removed.add(i)
        rest = "".join(" " if i in removed else char for i, char in enumerate(self.original))
        rest = re.sub(r"\s+", " ", rest).strip(" ,.;:-–—")
        rest = re.sub(r"\s+([,.!?])", r"\1", rest)
        if 0 in removed:  # "Ertaga majlis" -> "Majlis"
            rest = rest[:1].upper() + rest[1:]
        return rest


# ---------- Sana ----------

def _make_date(day: int, month: int, year: str | None, today: date) -> date:
    try:
        if year:
            return date(int(year) + (2000 if len(year) == 2 else 0), month, day)
        result = date(today.year, month, day)
        # Yil yozilmagan va sana o'tib ketgan: keyingi yil nazarda tutilgan
        return result if result >= today else date(today.year + 1, month, day)
    except ValueError as e:
        raise BadDateError from e


def _next_month_day(day: int, today: date) -> date:
    if not 1 <= day <= 31:
        raise BadDateError
    while today.day != day:
        today += timedelta(days=1)
    return today


def _is_numeric_date(m: re.Match) -> bool:
    if not (1 <= int(m["d"]) <= 31 and 1 <= int(m["m"]) <= 12):
        return False
    if m["y"] or m["before_time"] is not None:
        return True
    if m["sep"] != ".":
        return False
    rest = m.string[m.end():].strip(" \x00,")
    return bool(m["tail"]) or not rest or (m.start() == 0 and len(m["m"]) == 2)


def _find_day(scan: _Scanner, today: date, weekdays: bool) -> tuple[date | None, int | None]:
    """(aniq sana, hafta kuni). Hafta kuni alohida: bugunmi yoki keyingi hafta, soatga bog'liq."""
    days: set[date] = set()

    for m in scan.take(MONTH_RE):
        days.add(_make_date(int(m["d1"] or m["d2"]), MONTHS[m["m1"] or m["m2"]], m["y"], today))
    for m in scan.take(NUMERIC_DATE_RE, _is_numeric_date):
        days.add(_make_date(int(m["d"]), int(m["m"]), m["y"], today))
    for m in scan.take(MONTH_DAY_RE):
        days.add(_next_month_day(int(m["d"]), today))
    for m in scan.take(DAY_WORD_RE):
        days.add(today + timedelta(days=DAY_WORDS[m["word"]]))

    next_week = bool(scan.take(NEXT_WEEK_RE))
    weekday = None
    if weekdays:
        found = list(WEEKDAY_RE.finditer(scan.text))
        names = {m["name"] for m in found}
        if len(names) > 1:
            raise BadDateError
        for m in found:
            weekday = recurrence.WEEKDAYS.index(m["name"])
            next_week = next_week or bool(m["next"])
            if not re.match(r"\s+namoz", scan.text[m.end():]):  # "Juma namozi" nomda qoladi
                scan.blank(m.start(), m.end())

    if weekday is not None and days:  # "25-dekabr juma": mos kelsa, sananing o'zi yetarli
        if any(d.weekday() != weekday for d in days):
            raise BadDateError
        weekday = None
    if next_week:
        monday = today + timedelta(days=7 - today.weekday())
        days.add(today + timedelta(days=7) if weekday is None else monday + timedelta(days=weekday))
        weekday = None

    if len(days) > 1:
        raise BadDateError
    return (days.pop() if days else None), weekday


# ---------- Vaqt ----------

def _since_midnight(hour: int, minute: int, period: str | None, spoken: bool) -> timedelta | None:
    """Kun boshidan o'tgan vaqt. "Kechasi 12" = 24 soat, ya'ni ertasi kun boshi.

    spoken: "soat 3" kabi og'zaki vaqt. Kun qismi aytilmagan bo'lsa, 1-6 kunduzgi deb olinadi."""
    if hour > 23 or minute > 59:
        return None
    if period in (EVENING, NIGHT) and hour == 12:
        hour = 24
    elif (
        (period == EVENING and 4 <= hour <= 11)
        or (period == NIGHT and 7 <= hour <= 11)
        or (period == DAYTIME and 1 <= hour <= 6)
        or (period is None and spoken and 1 <= hour <= 6)
    ):
        hour += 12
    return timedelta(hours=hour, minutes=minute)


def _find_times(scan: _Scanner) -> list[timedelta]:
    ranges = list(RANGE_RE.finditer(scan.text))
    text_before = scan.text
    for m in ranges:
        scan.blank(m.start(), m.end())

    found: list[tuple[re.Match, int, int, bool]] = []  # (bo'lak, soat, daqiqa, og'zakimi)
    for m in scan.take(CLOCK_RE):
        hour, minute = re.split("[:.]", m["clock"])
        found.append((m, int(hour), int(minute), False))
    for m in scan.take(HOUR_RE):
        found.append((m, int(m["h"]), 30 if m["half"] else 0, len(m["h"]) == 1))

    own_period: str | None = None
    if not found and not ranges:
        for m in scan.take(BARE_HOUR_RE):
            hour = m["h1"] or m["h2"]
            found.append((m, int(hour), 30 if m["half"] else 0, len(hour) == 1))
            own_period = own_period or (PERIODS[m["period"]] if m["period"] else None)

    for m in ranges:
        # Oraliq ish nomida qolsin: "Majlis 10:00-12:00"
        scan.text = scan.text[:m.start()] + text_before[m.start():m.end()] + scan.text[m.end():]
        hour, minute = re.split("[:.]", m["start"])
        found.append((m, int(hour), int(minute), False))

    found.sort(key=lambda item: item[0].start())
    for (left, *_), (right, *_) in zip(found, found[1:], strict=False):  # "8:00 va 20:00" dagi "va"
        if JOIN_RE.fullmatch(scan.text, left.end(), right.start()):
            scan.blank(left.end(), right.start())

    periods = [PERIODS[m["period"]] for m in scan.take(PERIOD_RE)]
    period = own_period or (periods[0] if len(set(periods)) == 1 and len(found) <= 1 else None)
    times = {_since_midnight(hour, minute, period, spoken) for _, hour, minute, spoken in found}
    return sorted(t for t in times if t is not None)[:MAX_TIMES]


# ---------- Nisbiy vaqt: "30 daqiqadan keyin" ----------

def _amount(text: str) -> float:
    return float(text) if text.isdigit() else NUMBERS[text]


def _find_relative(scan: _Scanner) -> tuple[timedelta | None, int | None]:
    """(soat/daqiqa, kunlar): "2 soatdan keyin" aniq vaqt, "3 kundan keyin" esa faqat sana."""
    matches = scan.take(RELATIVE_RE)
    if not matches:
        return None, None
    m = matches[0]
    minutes = _amount(m["a1"]) * UNIT_MINUTES[m["u1"]]
    if m["a2"]:
        minutes += _amount(m["a2"]) * UNIT_MINUTES[m["u2"]]
    if m["u1"] in ("kun", "hafta"):
        return None, int(minutes // 1440)
    return timedelta(minutes=minutes), None


# ---------- Umumiy ----------

def parse_task(text: str, now: datetime) -> ParsedTask:
    """Gapni tushunadi. `now`: foydalanuvchi vaqt zonasidagi aware datetime.

    Noto'g'ri yoki bir-biriga zid sana yozilgan bo'lsa BadDateError.
    """
    scan = _Scanner(text.strip())
    today = now.date()

    delta, days_later = _find_relative(scan)
    if delta is not None:
        due = now + delta
        if due.second or due.microsecond:  # yozilgan muddatdan erta eslatmaslik uchun yuqoriga yaxlitlanadi
            due = due.replace(second=0, microsecond=0) + timedelta(minutes=1)
        return ParsedTask(scan.title(), [due])

    repeat = recurrence.ONCE
    if found := recurrence.find(scan.text, today):
        repeat, start, end = found
        scan.blank(start, end)

    day, weekday = _find_day(scan, today, weekdays=not repeat)
    if days_later is not None:
        day = today + timedelta(days=days_later)
    times = _find_times(scan)

    if not (times or day or repeat or weekday is not None):
        return ParsedTask(scan.original)
    title = scan.title()

    if not times:
        if weekday is not None:
            day = recurrence.first_day(recurrence.weekly(weekday), today)
        elif day is None and repeat:
            day = recurrence.first_day(repeat, today)
        return ParsedTask(title, day=day, repeat=repeat)

    dues = []
    for at in times:
        due = datetime.combine(day or today, datetime.min.time(), tzinfo=now.tzinfo) + at
        if repeat:
            due = recurrence.first_due(repeat, due, now)
        elif weekday is not None:
            due = recurrence.first_due(recurrence.weekly(weekday), due, now)
        elif day is None and due <= now:  # sana yozilmagan, soat o'tib ketgan: ertaga
            due += timedelta(days=1)
        dues.append(due)
    return ParsedTask(title, sorted(dues), repeat=repeat)


def parse_when(text: str, now: datetime) -> ParsedTask | None:
    """Faqat sana (yoki sana va vaqt) yozilganda: '28.11', 'dushanba', 'ertaga 14:30'. Tushunarsiz bo'lsa None."""
    try:
        if m := PLAIN_DATE_RE.fullmatch(text.strip()):
            return ParsedTask("", day=_make_date(int(m["d"]), int(m["m"]), m["y"], now.date()))
        task = parse_task(text, now)
    except BadDateError:
        return None
    return None if task.title or task.repeat or len(task.dues) > 1 else task


def parse_time(text: str) -> tuple[int, int] | None:
    """Faqat vaqt yozilganda: '14:30', '18', 'kechqurun 8'. Tushunarsiz bo'lsa None."""
    if match := PLAIN_TIME_RE.match(text.strip()):
        hour, minute = int(match["h"]), int(match["m"] or 0)
        return (hour, minute) if hour <= 23 and minute <= 59 else None

    scan = _Scanner(text.strip())
    times = _find_times(scan)
    if len(times) != 1 or scan.title():
        return None
    hour, minute = divmod(int(times[0].total_seconds()) // 60, 60)
    return hour % 24, minute
