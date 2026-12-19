"""Oddiy gapdan ish nomi, sana, vaqt va takrorlanishni ajratib olish.

Tushunadigan gaplar (to'liq ro'yxat: tests/test_parser.py):
    Majlis ertaga 14:30                 Ertaga 14:30 da majlis
    Majlis dushanba soat 3 da           Tug'ilgan kun 25-dekabr 10:00
    Choy ichish 30 daqiqadan keyin      Dori ichish har kuni 8:00 va 20:00
    Встреча в понедельник в 3 часа      Call mom tomorrow at 5 pm

Qanday ishlaydi: matn lotincha kichik harfga o'giriladi, undan sana va vaqt bo'laklari birma-bir
topilib, o'chirib boriladi. Asl matnda nima qolsa, shu ish nomi bo'ladi.

Qoida: shubhali holatda taxmin qilinmaydi. Sana yoki vaqt topilmasa, bot foydalanuvchidan so'raydi.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import NamedTuple

from bot.utils import recurrence
from bot.utils.latin import normalize
from bot.utils.words import (
    AM, DAY_PARTS, DAY_WORDS, DAYTIME, EVENING, HOUR_PARTS, MARTA, MONTHS, MONTHS_SHORT, NIGHT, NOON, NUMBERS,
    NUMBERS_EN, NUMBERS_RU, NUMBERS_UZ, PERIODS, PM, UNIT_MINUTES, UNITS_EN, UNITS_RU, UNITS_UZ, WEEKDAYS,
    WEEKDAYS_EN_SHORT, WEEKDAYS_RU_SHORT, any_of, lat,
)

MAX_TIMES = 6  # bitta gapda: "har kuni 8:00, 14:00 va 20:00"

_BLANK = "\x00"  # topilgan bo'lak o'rniga qo'yiladi: uzunlik saqlanadi, so'z chegarasi bo'ladi

_CLOCK = r"(?:[01]?\d|2[0-3])[:.][0-5]\d"
_AT = r"(?:\s*-?\s*(?:gacha|dan|da|ga)(?!\w))?"  # "14:30 da", "14:30ga"
_PART = any_of(HOUR_PARTS)
_DAY_PART = rf"(?:\s+(?P<part>{any_of(DAY_PARTS)}))?"  # "tomorrow morning"
# Sana oldidagi so'zlar: "в понедельник", "на завтра", "on Monday". "to do tomorrow" dagi "do" emas
_ON = r"(?:(?:vo|v|na|ko|k|on|by|for|(?<!to\s)do)\s+)?"

# Muddat: har tilda o'z tartibi bor
_AMOUNT_UZ, _UNIT_UZ = rf"(?:\d{{1,3}}|{any_of(NUMBERS_UZ)})", any_of(UNITS_UZ)
_AMOUNT_RU, _UNIT_RU = rf"(?:\d{{1,3}}|{any_of(NUMBERS_RU)})", any_of(UNITS_RU)
_AMOUNT_EN, _UNIT_EN = rf"(?:\d{{1,3}}|{any_of(NUMBERS_EN)})", any_of(UNITS_EN)
RELATIVE_RES = [
    re.compile(
        rf"(?<!\w)(?P<a1>{_AMOUNT_UZ})\s*(?P<u1>{_UNIT_UZ})(?:\s+(?P<a2>{_AMOUNT_UZ})\s*(?P<u2>{_UNIT_UZ}))?"
        r"(?:dan)?\s+(?:keyin|so'ng)(?!\w)"
    ),
    re.compile(  # "через 30 минут", "через час", "через 1 час 20 минут"
        rf"(?<!\w){lat('через')}\s+(?:(?P<a1>{_AMOUNT_RU})\s*)?(?P<u1>{_UNIT_RU})"
        rf"(?:\s+(?:i\s+)?(?P<a2>{_AMOUNT_RU})\s*(?P<u2>{_UNIT_RU}))?(?!\w)"
    ),
    re.compile(  # "in 30 minutes", "in an hour and a half", "2 hours from now"
        rf"(?<!\w)(?:(?:in|after)\s+)(?P<a1>{_AMOUNT_EN})\s*(?P<u1>{_UNIT_EN})"
        rf"(?:(?P<half>\s+and\s+a\s+half)|\s+(?:and\s+)?(?P<a2>{_AMOUNT_EN})\s*(?P<u2>{_UNIT_EN}))?(?![\w'])"
    ),
    re.compile(rf"(?<!\w)(?P<a1>{_AMOUNT_EN})\s*(?P<u1>{_UNIT_EN})\s+(?:from\s+now|later)(?!\w)"),
]

DAY_WORD_RE = re.compile(rf"(?<!\w){_ON}(?P<word>{any_of(DAY_WORDS)}){_DAY_PART}(?![\w'])")
_NEXT = any_of(["kelasi", "keyingi", "next", "следующий", "следующую", "следующее", "следующей", "следующего"])
_THIS = any_of(["shu", "bu", "this", "этот", "эту", "это", "ближайший", "ближайшую", "ближайшее"])
NEXT_WEEK_RE = re.compile(
    rf"(?<!\w)(?:(?:kelasi|keyingi)\s+hafta(?:da|ning)?|next\s+week|(?:na\s+)?{lat('следующей')}\s+{lat('неделе')})(?!\w)"
)
WEEKDAY_RE = re.compile(
    rf"(?<!\w){_ON}(?:(?P<next>{_NEXT})\s+|(?:{_THIS})\s+)?(?P<name>{any_of(WEEKDAYS)})"
    rf"(?:gacha|da|ga)?(?:\s+kuni(?:gacha|da|ga)?)?{_DAY_PART}(?![\w'])"
)
WEEKDAY_SHORT_RE = re.compile(
    rf"(?<!\w)(?:(?:vo|v)\s+(?P<ru>{any_of(WEEKDAYS_RU_SHORT)})"
    rf"|(?:on|this|(?P<next>next))\s+(?P<en>{any_of(WEEKDAYS_EN_SHORT)}){_DAY_PART})(?![\w'])"
)
_DATE_TAIL = r"(?:gacha|da|ga)?(?:\s+kuni)?"
MONTH_RE = re.compile(
    rf"(?<![\w.:]){_ON}(?:the\s+)?"
    rf"(?:(?P<d1>\d{{1,2}})\s*-?\s*(?:(?:i?nchi|chi|go|ye|e|st|nd|rd|th)\s+)?(?:of\s+)?(?P<m1>{any_of(MONTHS, MONTHS_SHORT)})"
    rf"|(?P<m2>{any_of(MONTHS)})(?:ning)?\s+(?:the\s+)?(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?(?![\d:]|\.\d)(?:\s*-?\s*(?:sanasi|kuni))?)"
    rf"{_DATE_TAIL}(?:,?\s+(?P<y>20\d\d)(?![\d:])(?:\s*-?\s*(?:yil(?:da)?|{lat('года')}|g(?!\w)))?)?(?!\w)"
)
# Oy aytilmagan kun: "5-kuni", "20-sanada", "5 числа", "on the 25th". "on the 5th floor" sana emas
_DAY_END = r"(?=\s*(?:$|[\x00,.\d]|(?:v|at)\s))"
MONTH_DAY_RE = re.compile(
    rf"(?<![\w.:-])(?:(?P<d1>\d{{1,2}})\s*(?:-\s*(?:kuni|sana(?:da|si)?)|\s+sanada)"
    rf"|{_ON}(?P<d2>\d{{1,2}})(?:\s*-?\s*go)?\s+{lat('числа')}"
    rf"|{_ON}(?P<d3>\d{{1,2}})\s*-\s*go{_DAY_END}"
    rf"|(?:on\s+)?the\s+(?P<d4>\d{{1,2}})(?:st|nd|rd|th){_DAY_END})(?!\w)"
)
# "28.11", "28.11.2026". "2.5 litr", "1/2 tabletka" sana emas, shuning uchun atrofiga ham qaraladi
NUMERIC_DATE_RE = re.compile(
    rf"(?<![\w.:/-])(?P<d>\d{{1,2}})(?P<sep>[./-])(?P<m>\d{{1,2}})(?:(?P=sep)(?P<y>\d{{4}}|\d{{2}}))?(?![\w:/-])"
    r"(?!\.\d)(?P<tail>\s*-?\s*(?:gacha|kuni|da|ga)(?!\w))?"
    rf"(?P<before_time>(?=\s+(?:(?:soat|v|k|at|by)\s+)?{_CLOCK}))?"
)

# Vaqt oralig'i: boshlanishi olinadi, matn esa ish nomida qoladi ("Majlis 10:00-12:00")
_TO = r"(?:\s*[-–—]\s*|\s+(?:do|to|till|until)\s+)"
RANGE_RE = re.compile(
    rf"(?<![\w.:])(?:soat\s+)?(?P<start>{_CLOCK})(?:{_TO}|\s*dan\s+){_CLOCK}(?:\s*gacha)?(?![\w:])"
)
_HOUR_12 = r"\d{1,2}(?:[:.][0-5]\d)?"
RANGE_12_RE = re.compile(  # "3-5 pm", "from 10 am to 12 pm"
    rf"(?<![\w.:-])(?P<start>{_HOUR_12})(?:\s*(?P<a1>[ap])\.?m\.?)?{_TO}(?P<end>{_HOUR_12})\s*(?P<a2>[ap])\.?m\b(?!\w)"
)
CLOCK_12_RE = re.compile(
    r"(?<![\w.:-])(?:(?:at|by)\s+)?(?P<h>\d{1,2})(?:[:.](?P<min>[0-5]\d))?\s*(?P<ap>[ap])(?:m|\.\s?m\.?)(?!\w)"
)
CLOCK_RE = re.compile(
    rf"(?<![\w.:])(?:(?:v|k|na|s|at|by|(?<!to\s)do)\s+)?(?:soat\s+)?(?P<clock>{_CLOCK})(?![\d:]|\.\d)"
    rf"(?:\s*{lat('часов')})?(?:\s+(?P<part>{_PART}))?{_AT}(?!\w)"
)
_COUNTED = r"(?!\s*(?:ta|dona|kishi|nafar|marta)(?!\w))"  # "soat 2 ta" = ikkita soat
HOUR_RE = re.compile(
    rf"(?<!\w)soat\s+(?P<h>\d{{1,2}})(?![\d:.])(?P<half>\s+yarim(?:da|ga)?)?{_COUNTED}{_AT}(?!\w)"
)
HOUR_RU_RE = re.compile(  # "в 3 часа", "к 18 часам", "в 8 часов вечера"
    rf"(?<!\w)(?:v|k)\s+(?P<h>\d{{1,2}})\s*(?:{any_of(['час', 'часа', 'часов', 'часам', 'ч'])})"
    rf"(?:\s+(?P<min>[0-5]?\d)\s*(?:{any_of(['минут', 'мин'])}))?(?:\s+(?P<part>{_PART}))?(?!\w)"
)
_PART_SAFE = any_of(set(HOUR_PARTS) - {lat("дня")})  # "на 3 дня" = uch kunga
HOUR_PART_RE = re.compile(  # "8 утра", "в 3 дня"
    rf"(?<![\w.:-])(?:(?:(?:v|k|na|do|s)\s+)?(?P<h>\d{{1,2}})\s+(?P<part>{_PART_SAFE})"
    rf"|(?:v|k)\s+(?P<h2>\d{{1,2}})\s+(?P<part2>{lat('дня')}))(?!\w)"
)
ONE_RU_RE = re.compile(rf"(?<!\w)v\s+{lat('час')}(?:\s+(?P<part>{_PART}))?(?!\w)")  # "в час дня"
NOON_RE = re.compile(rf"(?<!\w)(?:v|k|at|by)\s+(?P<name>{any_of(NOON)})(?!\w)")
# "soat" so'zisiz: faqat "8 da" yoki "ertalab 8"
BARE_HOUR_RE = re.compile(
    rf"(?<![\w.:-])(?:(?P<period>{any_of(PERIODS)})\s+(?P<h1>\d{{1,2}})(?![\d:.])(?P<half>\s+yarim(?:da)?)?{_COUNTED}{_AT}"
    rf"|(?P<h2>\d{{1,2}})\s*(?:larda|da))(?!\w)"
)
# "в 3", "at 3": faqat gap shu yerda tugasa yoki old so'z kelsa. "в 5 классе", "at 5 Main street" vaqt emas
BARE_AT_RE = re.compile(
    r"(?<!\w)(?:v|at)\s+(?P<h>\d{1,2})(?![\d:]|\.\d)"
    r"(?:\s*o'clock(?!\w)|(?=\s*(?:$|[\x00,.!?])|\s+(?:k|u|s|na|v|po|za|dlya|with|to|in|on|for)\s|\s+(?:i|and)\s+(?:v|at)\s+\d))"
)
# Kun qismi aytilgan bo'lsa, "утром в 7", "every evening at 9" aniq vaqt
AT_WITH_PERIOD_RE = re.compile(r"(?<!\w)(?:v|at)\s+(?P<h>\d{1,2})(?![\d:]|\.\d)(?!\w)")
# "с днём рождения" kun qismi emas
PERIOD_RE = re.compile(rf"(?<!\w)(?<!^s\s)(?<!\ss\s)(?P<period>{any_of(PERIODS)})(?!\w)")
JOIN_RE = re.compile(r"[\s\x00]*(?:,\s*(?:va|i|and)|,|va|hamda|i|and|&)[\s\x00]*")
# "Напомни мне завтра позвонить маме", "Remind me to call mom": ish nomi emas
REMIND_RE = re.compile(
    rf"^\s*(?:{lat('напомни')}(?:te)?(?:\s+{lat('мне')})?|remind\s+me)(?!\w)"
)
REMIND_TAIL_RE = re.compile(r"^[\s\x00]*(?:to|about|that)(?=\s)")

PLAIN_DATE_RE = re.compile(r"(?P<d>\d{1,2})(?P<sep>[./-])(?P<m>\d{1,2})(?:[./-](?P<y>\d{4}|\d{2}))?")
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


class _Time(NamedTuple):
    start: int  # matndagi o'rni
    end: int
    hour: int
    minute: int
    period: str | None = None  # o'ziga tegishli kun qismi: "8 вечера", "3 pm"
    spoken: bool = False  # "soat 3" kabi og'zaki vaqt


class _Scanner:
    """Matndan bo'laklarni topadi va topilganini o'chirib boradi."""

    def __init__(self, text: str) -> None:
        self.original = text
        self.text, self.origin = normalize(text)
        self.times: list[_Time] = []
        self.reminded = False
        self.periods: list[str] = []  # gapda aytilgan kun qismlari
        self._held: list[tuple[int, str]] = []

    def blank(self, start: int, end: int) -> None:
        self.text = self.text[:start] + _BLANK * (end - start) + self.text[end:]

    def take(self, pattern: re.Pattern, accept: Callable[[re.Match], bool] = bool) -> list[re.Match]:
        matches = [m for m in pattern.finditer(self.text) if accept(m)]
        for m in matches:
            self.blank(m.start(), m.end())
        return matches

    def hold(self, m: re.Match) -> None:
        """Vaqtincha yashiradi: boshqa qoidalar tegmaydi, release() dan keyin ish nomida qoladi."""
        self._held.append((m.start(), m.group()))
        self.blank(m.start(), m.end())

    def release(self) -> None:
        for start, text in self._held:
            self.text = self.text[:start] + text + self.text[start + len(text):]
        self._held.clear()

    def title(self) -> str:
        if self.reminded:  # "Remind me tomorrow to call mom" -> "Call mom"
            self.take(REMIND_TAIL_RE)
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

def _day_month(m: re.Match) -> tuple[int, int]:
    """Kun oldin yoziladi. "12/25" kabi amerikacha yozuv faqat boshqacha o'qib bo'lmasa qabul qilinadi."""
    first, second = int(m["d"]), int(m["m"])
    return (second, first) if m["sep"] == "/" and second > 12 else (first, second)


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


def _is_numeric_date(m: re.Match, times: list[_Time]) -> bool:
    day, month = _day_month(m)
    if not (1 <= day <= 31 and 1 <= month <= 12):
        return False
    before_12h = any(not m.string[m.end():time.start].strip() for time in times if time.start > m.end())
    if m["y"] or m["before_time"] is not None or before_12h:  # "28.11 10 am"
        return True
    if m["sep"] != ".":
        return False
    rest = m.string[m.end():].strip(" \x00,")
    return bool(m["tail"]) or not rest or (m.start() == 0 and len(m["m"]) == 2)


def _find_day(scan: _Scanner, today: date, weekdays: bool, lang: str) -> tuple[date | None, int | None]:
    """(aniq sana, hafta kuni). Hafta kuni alohida: bugunmi yoki keyingi hafta, soatga bog'liq."""
    days: set[date] = set()

    months = MONTHS | MONTHS_SHORT
    for m in scan.take(MONTH_RE, lambda m: lang == "ru" or MARTA not in (m["m1"], m["m2"])):
        days.add(_make_date(int(m["d1"] or m["d2"]), months[m["m1"] or m["m2"]], m["y"], today))
    for m in scan.take(NUMERIC_DATE_RE, lambda m: _is_numeric_date(m, scan.times)):
        days.add(_make_date(*_day_month(m), m["y"], today))
    for m in scan.take(MONTH_DAY_RE):
        days.add(_next_month_day(int(m["d1"] or m["d2"] or m["d3"] or m["d4"]), today))
    for m in scan.take(DAY_WORD_RE):
        days.add(today + timedelta(days=DAY_WORDS[m["word"]]))
        if m["part"] or m["word"] == "tonight":
            scan.periods.append(DAY_PARTS[m["part"] or "evening"])

    next_week = bool(scan.take(NEXT_WEEK_RE))
    weekday = None
    if weekdays:
        found = [(m, WEEKDAYS[m["name"]]) for m in WEEKDAY_RE.finditer(scan.text)]
        found += [
            (m, WEEKDAYS_RU_SHORT[m["ru"]] if m["ru"] else WEEKDAYS_EN_SHORT[m["en"]])
            for m in WEEKDAY_SHORT_RE.finditer(scan.text)
        ]
        if len({number for _, number in found}) > 1:
            raise BadDateError
        for m, weekday in found:
            next_week = next_week or bool(m["next"])
            if m["part"]:
                scan.periods.append(DAY_PARTS[m["part"]])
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

# Kun qismi aytilganda qaysi soatlar tushdan keyingi: "kechqurun 7" = 19:00, "soat 3" = 15:00
_AFTERNOON_HOURS = {EVENING: range(4, 12), NIGHT: range(7, 12), DAYTIME: range(1, 7), "spoken": range(1, 7)}


def _since_midnight(hour: int, minute: int, period: str | None, spoken: bool) -> timedelta | None:
    """Kun boshidan o'tgan vaqt. "Kechasi 12" = 24 soat, ya'ni ertasi kun boshi.

    spoken: "soat 3" kabi og'zaki vaqt. Kun qismi aytilmagan bo'lsa, 1-6 kunduzgi deb olinadi."""
    if hour > 24 or minute > 59:
        return None
    if period in (AM, PM):
        hour = hour % 12 + (12 if period == PM else 0) if hour <= 12 else hour
    elif period in (EVENING, NIGHT) and hour == 12:
        hour = 24
    elif hour in _AFTERNOON_HOURS.get(period if period or not spoken else "spoken", ()):
        hour += 12
    return timedelta(hours=hour, minutes=minute)


def _hour_minute(clock: str) -> tuple[int, int]:
    hour, _, minute = clock.replace(".", ":").partition(":")
    return int(hour), int(minute or 0)


def _find_12h(scan: _Scanner) -> None:
    """Inglizcha "5 pm", "3-5 pm". Sanadan oldin qidiriladi: "3.10 pm" 3-oktabr emas."""
    for m in RANGE_12_RE.finditer(scan.text):
        (hour, minute), (end_hour, end_minute) = _hour_minute(m["start"]), _hour_minute(m["end"])
        period = {"a": AM, "p": PM}.get(m["a1"] or "")
        if period is None:  # "3-5 pm" = 15:00, "10-12 pm" = 10:00: tugashiga eng yaqini
            end = (end_hour % 12 + (12 if m["a2"] == "p" else 0), end_minute)
            period = PM if (hour % 12 + 12, minute) < end else AM
        scan.times.append(_Time(m.start(), m.end(), hour, minute, period))
        scan.hold(m)
    for m in scan.take(CLOCK_12_RE, lambda m: int(m["h"]) <= 23):
        scan.times.append(_Time(m.start(), m.end(), int(m["h"]), int(m["min"] or 0), AM if m["ap"] == "a" else PM))


def _find_times(scan: _Scanner) -> list[timedelta]:
    found = scan.times

    def add(m: re.Match, hour: str | int, minute: str | int = 0, part: str | None = None, spoken: bool = False) -> None:
        found.append(_Time(m.start(), m.end(), int(hour), int(minute), HOUR_PARTS.get(part or ""), spoken))

    for m in RANGE_RE.finditer(scan.text):
        add(m, *_hour_minute(m["start"]))
        scan.hold(m)
    for m in scan.take(CLOCK_RE):
        add(m, *_hour_minute(m["clock"]), m["part"])
    for m in scan.take(HOUR_RE):
        add(m, m["h"], 30 if m["half"] else 0, spoken=len(m["h"]) == 1)
    for m in scan.take(HOUR_RU_RE):
        add(m, m["h"], m["min"] or 0, m["part"], spoken=len(m["h"]) == 1)
    for m in scan.take(HOUR_PART_RE):
        add(m, m["h"] or m["h2"], 0, m["part"] or m["part2"])
    for m in scan.take(ONE_RU_RE):
        add(m, 1, 0, m["part"], spoken=True)
    for m in scan.take(NOON_RE):
        add(m, NOON[m["name"]])

    if not found:
        for m in scan.take(BARE_HOUR_RE):
            hour = m["h1"] or m["h2"]
            add(m, hour, 30 if m["half"] else 0, spoken=len(hour) == 1)
            if m["period"]:
                scan.periods.append(PERIODS[m["period"]])
    if not found:
        has_period = scan.periods or PERIOD_RE.search(scan.text)
        for m in scan.take(AT_WITH_PERIOD_RE if has_period else BARE_AT_RE):
            add(m, m["h"], spoken=len(m["h"]) == 1)

    scan.release()
    found.sort()
    for left, right in zip(found, found[1:], strict=False):  # "8:00 va 20:00" dagi "va"
        if JOIN_RE.fullmatch(scan.text, left.end, right.start):
            scan.blank(left.end, right.start)

    # Kun qismi alohida aytilgan bo'lsa ("kechqurun ... soat 8"), yagona vaqtga tegishli
    scan.periods += [PERIODS[m["period"]] for m in scan.take(PERIOD_RE)]
    common = scan.periods[0] if len(set(scan.periods)) == 1 and len(found) == 1 else None
    times = {_since_midnight(time.hour, time.minute, time.period or common, time.spoken) for time in found}
    return sorted(time for time in times if time is not None)[:MAX_TIMES]


# ---------- Nisbiy vaqt: "30 daqiqadan keyin" ----------

def _amount(text: str) -> float:
    return float(text) if text.isdigit() else NUMBERS[text]


def _find_relative(scan: _Scanner) -> tuple[timedelta | None, int | None]:
    """(soat/daqiqa, kunlar): "2 soatdan keyin" aniq vaqt, "3 kundan keyin" esa faqat sana."""
    matches = [m for pattern in RELATIVE_RES for m in scan.take(pattern)]
    if not matches:
        return None, None
    m = matches[0].groupdict()
    unit = UNIT_MINUTES[m["u1"]]
    minutes = (_amount(m["a1"]) if m["a1"] else 1) * unit  # "через час"
    if m.get("half"):
        minutes += unit / 2
    elif m.get("a2"):
        minutes += _amount(m["a2"]) * UNIT_MINUTES[m["u2"]]
    if unit >= 1440:
        return None, int(minutes // 1440)
    return timedelta(minutes=minutes), None


# ---------- Umumiy ----------

def parse_task(text: str, now: datetime, lang: str = "uz") -> ParsedTask:
    """Gapni tushunadi. `now`: foydalanuvchi vaqt zonasidagi aware datetime.

    Uchala til ham doim tushuniladi, `lang` faqat ikki ma'noli so'zlar uchun kerak ("3 marta", "8 марта").

    Noto'g'ri yoki bir-biriga zid sana yozilgan bo'lsa BadDateError.
    """
    scan = _Scanner(text.strip())
    today = now.date()
    scan.reminded = bool(scan.take(REMIND_RE))

    delta, days_later = _find_relative(scan)
    if delta is not None:
        due = now + delta
        if due.second or due.microsecond:  # yozilgan muddatdan erta eslatmaslik uchun yuqoriga yaxlitlanadi
            due = due.replace(second=0, microsecond=0) + timedelta(minutes=1)
        return ParsedTask(scan.title(), [due])

    repeat = recurrence.ONCE
    if found := recurrence.find(scan.text, today):
        repeat = found.rule
        scan.blank(found.start, found.end)
        if found.period:
            scan.periods.append(found.period)

    _find_12h(scan)
    day, weekday = _find_day(scan, today, weekdays=not repeat, lang=lang)
    if days_later is not None:
        day = today + timedelta(days=days_later)
        if weekday is not None:  # "2 haftadan keyin dushanba": o'sha haftaning dushanbasi
            day += timedelta(days=weekday - day.weekday())
            weekday = None
    times = _find_times(scan)

    if not (times or day or repeat or weekday is not None):
        return ParsedTask(scan.title() if scan.reminded else scan.original)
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


def parse_when(text: str, now: datetime, lang: str = "uz") -> ParsedTask | None:
    """Faqat sana (yoki sana va vaqt) yozilganda: '28.11', 'dushanba', 'ertaga 14:30'. Tushunarsiz bo'lsa None."""
    try:
        if m := PLAIN_DATE_RE.fullmatch(text.strip()):
            return ParsedTask("", day=_make_date(*_day_month(m), m["y"], now.date()))
        task = parse_task(text, now, lang)
    except BadDateError:
        return None
    return None if task.title or task.repeat or len(task.dues) > 1 else task


def parse_time(text: str) -> tuple[int, int] | None:
    """Faqat vaqt yozilganda: '14:30', '18', 'kechqurun 8'. Tushunarsiz bo'lsa None."""
    if match := PLAIN_TIME_RE.match(text.strip()):
        hour, minute = int(match["h"]), int(match["m"] or 0)
        return (hour, minute) if hour <= 23 and minute <= 59 else None

    scan = _Scanner(text.strip())
    _find_12h(scan)
    times = _find_times(scan)
    if len(times) != 1 or scan.title():
        return None
    hour, minute = divmod(int(times[0].total_seconds()) // 60, 60)
    return hour % 24, minute
