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
from typing import NamedTuple

from bot.i18n import t
from bot.utils.timeutils import to_local, to_utc
from bot.utils.words import (
    ALL_WEEKDAYS, DAY_PARTS, EVENING, MORNING, NIGHT, WEEKDAYS_EN, WEEKDAYS_EN_PLURAL, WEEKDAYS_EN_SHORT,
    WEEKDAYS_RU, WEEKDAYS_RU_PLURAL, WEEKDAYS_UZ, any_of, lat,
)

ONCE = ""
DAILY = "daily"
WORKDAYS = "weekly:0,1,2,3,4"

_UZ_DAY = any_of(WEEKDAYS_UZ)
_REPEAT_UZ = re.compile(
    rf"(?<!\w)(?:har|xar)\s+(?:"
    rf"(?P<daily>kuni|kun)"
    rf"|(?P<work>ish\s+kun(?:lar)?i)"
    rf"|(?:hafta(?:da|ning)?\s+)?(?P<days>(?:{_UZ_DAY})(?:(?:\s*,\s*|\s+va\s+|\s+)(?:har\s+)?(?:{_UZ_DAY}))*)(?:\s+kun(?:lar)?i)?"
    rf"|(?P<week>hafta(?:da)?)"
    rf"|(?P<month>oy)(?:ning|da)?(?:\s+(?P<mday>3[01]|[12]\d|0?[1-9])(?![\d:.])(?:\s*-?\s*(?:kuni|sanasida|sanasi|sanada|sana))?)?"
    rf")(?!\w)"
)

_RU_EVERY = any_of(["каждый", "каждую", "каждое", "каждые", "каждого"])
_RU_DAY, _RU_DAYS = any_of(WEEKDAYS_RU), any_of(WEEKDAYS_RU_PLURAL)
_RU_NUMBER = rf"(?P<mday>3[01]|[12]\d|0?[1-9])(?![\d:.])(?:\s*-?\s*(?:go|ye|e))?(?:\s+(?:{any_of(['числа', 'число'])}))?"
_REPEAT_RU = re.compile(
    rf"(?<!\w)(?:"
    rf"(?P<daily>(?:{_RU_EVERY})\s+(?:{any_of(['день'])}|(?P<part>{any_of(['утро', 'вечер', 'ночь'])}))|{any_of(['ежедневно'])})"
    rf"|(?P<work>(?:{_RU_EVERY})\s+(?:{any_of(['будний день', 'рабочий день'])})"
    rf"|{any_of(['по будням', 'в будни', 'по будним дням', 'по рабочим дням', 'в рабочие дни'])})"
    rf"|(?P<weekend>(?:{_RU_EVERY})\s+{any_of(['выходные'])}|{any_of(['по выходным', 'в выходные'])})"
    rf"|(?:v\s+)?(?:{_RU_EVERY})\s+(?P<days>(?:{_RU_DAY})(?:(?:\s*,\s*|\s+i\s+)(?:(?:{_RU_EVERY})\s+)?(?:{_RU_DAY}))*)"
    rf"|po\s+(?P<days2>(?:{_RU_DAYS})(?:(?:\s*,\s*|\s+i\s+)(?:po\s+)?(?:{_RU_DAYS}))*)"
    rf"|(?P<week>(?:{_RU_EVERY})\s+{any_of(['неделю'])}|{any_of(['еженедельно'])})"
    rf"|(?P<month>(?:{_RU_EVERY})\s+{any_of(['месяц'])}|{any_of(['ежемесячно'])})(?:\s+{_RU_NUMBER})?"
    rf"|(?P<month2>{_RU_NUMBER.replace('mday', 'mday2')}\s+(?:{_RU_EVERY})\s+{any_of(['месяца'])})"
    rf"|(?P<month3>(?:{_RU_EVERY})\s+(?P<mday3>3[01]|[12]\d|0?[1-9])(?:\s*-?\s*(?:go|ye|e))?\s+(?:{any_of(['числа', 'число'])}))"
    rf")(?!\w)"
)

_EN_DAY, _EN_DAYS = any_of(WEEKDAYS_EN, WEEKDAYS_EN_SHORT), any_of(WEEKDAYS_EN_PLURAL)
_EN_AND = r"(?:\s*,\s*(?:and\s+)?|\s+and\s+|\s*&\s*)"
_EN_NUMBER = r"(?P<mday>3[01]|[12]\d|0?[1-9])(?![\d:.])(?:st|nd|rd|th)?"
_REPEAT_EN = re.compile(
    rf"(?<!\w)(?:"
    rf"(?P<daily>(?:every|each)\s+(?:day|(?P<part>{any_of(DAY_PARTS)}))|everyday"
    rf"|daily(?=\s*(?:$|[\x00,.\d]|at\s)))"  # "daily report" esa ish nomi
    rf"|(?P<work>(?:every|each)\s+(?:weekday|workday|working\s+day)|(?:on\s+)?weekdays)"
    rf"|(?P<weekend>every\s+weekend|(?:on\s+)?weekends)"
    rf"|(?:on\s+)?(?:every|each)\s+(?P<days>(?:{_EN_DAY})(?:{_EN_AND}(?:every\s+)?(?:{_EN_DAY}))*)"
    rf"|(?:on\s+)?(?P<days2>(?:{_EN_DAYS})(?:{_EN_AND}(?:on\s+)?(?:{_EN_DAYS}))*)"
    rf"|(?P<week>(?:every|each)\s+week|weekly(?=\s*(?:$|[\x00,.\d]|at\s)))"
    rf"|(?P<month>(?:every|each)\s+month|monthly(?=\s*(?:$|[\x00,.\d]|at\s|on\s)))(?:\s+(?:on\s+)?(?:the\s+|day\s+)?{_EN_NUMBER})?"
    rf"|(?P<month2>(?:on\s+)?(?:the\s+)?{_EN_NUMBER.replace('mday', 'mday2')}\s+(?:of\s+)?(?:every|each)\s+month)"
    rf"|(?P<month3>every\s+(?P<mday3>3[01]|[12]\d|0?[1-9])(?:st|nd|rd|th))(?=\s*(?:$|[\x00,.\d]|at\s))"
    rf")(?![\w'])"
)
_REPEAT_PARTS = {lat("утро"): MORNING, lat("вечер"): EVENING, lat("ночь"): NIGHT} | DAY_PARTS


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
    """Qoida joriy tilda: 'Har kuni', 'Har dushanba, juma'."""
    if rule == DAILY:
        return t("repeat_daily")
    if rule == WORKDAYS:
        return t("repeat_workdays")
    if rule.startswith("weekly:"):
        names = t("repeat_weekdays")
        return t("repeat_weekly", days=", ".join(names[d] for d in _weekly_days(rule)))
    if rule.startswith("monthly:"):
        return t("repeat_monthly", day=rule.split(":")[1])
    return t("repeat_once")


class Found(NamedTuple):
    rule: str
    start: int
    end: int
    period: str | None  # "har kuni" emas, "каждый вечер" yozilgan bo'lsa: kun qismi


def find(text: str, today: date) -> Found | None:
    """Matndan takrorlanishni topadi: 'dori har kuni 21:00' -> ('daily', 5, 13, None).

    Matn latin.normalize() dan o'tgan bo'lishi kerak.
    """
    for pattern in (_REPEAT_UZ, _REPEAT_RU, _REPEAT_EN):
        if match := pattern.search(text):
            break
    else:
        return None

    groups = match.groupdict()
    period = None
    if groups["daily"]:
        rule = DAILY
        period = _REPEAT_PARTS.get(groups.get("part") or "")
    elif groups["work"]:
        rule = WORKDAYS
    elif groups.get("weekend"):
        rule = weekly(5, 6)
    elif names := groups["days"] or groups.get("days2"):
        rule = weekly(*(ALL_WEEKDAYS[word] for word in re.findall(r"\w+", names) if word in ALL_WEEKDAYS))
    elif groups["week"]:
        rule = weekly(today.weekday())
    else:
        rule = monthly(int(groups["mday"] or groups.get("mday2") or groups.get("mday3") or today.day))
    return Found(rule, match.start(), match.end(), period)
