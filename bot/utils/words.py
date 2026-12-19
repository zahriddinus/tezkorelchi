"""Sana va vaqt so'zlari: o'zbekcha, ruscha, inglizcha (parser.py va recurrence.py uchun).

Matn qidiruvdan oldin lotinchaga o'giriladi (latin.normalize), shuning uchun ruscha so'zlar ham
xuddi shu yo'l bilan o'giriladi: "завтра" -> "zavtra". Bu yerda ular asl holida yoziladi.
"""

import re
from collections.abc import Iterable

from bot.utils.latin import normalize


def lat(word: str) -> str:
    return normalize(word)[0]


def any_of(*groups: Iterable[str]) -> str:
    """Regex: so'zlardan istalgan biri. Uzunlari oldinda turadi ("bir yarim" "bir" dan oldin topilsin)."""
    return "|".join(sorted({re.escape(lat(word)) for group in groups for word in group}, key=len, reverse=True))


def _index(*rows: str) -> dict[str, int]:
    """Har bir qatordagi so'zlar -> qator raqami."""
    return {lat(word): number for number, row in enumerate(rows) for word in row.split()}


# ---------- Hafta kunlari (0 = dushanba) ----------

WEEKDAYS_UZ = _index("dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba", "yakshanba")
WEEKDAYS_RU = _index(
    "понедельник понедельнику понедельника", "вторник вторнику вторника", "среда среду среде среды",
    "четверг четвергу четверга", "пятница пятницу пятнице пятницы", "суббота субботу субботе субботы",
    "воскресенье воскресенью воскресенья",
)
WEEKDAYS_RU_PLURAL = _index(
    "понедельникам", "вторникам", "средам", "четвергам", "пятницам", "субботам", "воскресеньям",
)
WEEKDAYS_EN = _index(
    "monday mon", "tuesday tues tue", "wednesday wed", "thursday thurs thur thu", "friday fri", "saturday", "sunday",
)
WEEKDAYS_EN_PLURAL = _index("mondays", "tuesdays", "wednesdays", "thursdays", "fridays", "saturdays", "sundays")
# Boshqa ma'nosi ham bor qisqartmalar: faqat old so'z bilan olinadi ("в пт", "on sat", "every sun")
WEEKDAYS_RU_SHORT = _index("пн", "вт", "ср", "чт", "пт", "сб", "вс")
WEEKDAYS_EN_SHORT = {"sat": 5, "sun": 6}

WEEKDAYS = WEEKDAYS_UZ | WEEKDAYS_RU | WEEKDAYS_EN
ALL_WEEKDAYS = WEEKDAYS | WEEKDAYS_RU_PLURAL | WEEKDAYS_EN_PLURAL | WEEKDAYS_RU_SHORT | WEEKDAYS_EN_SHORT

# ---------- Oylar ----------

MONTHS = {name: number + 1 for name, number in (
    _index("yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust",
           "sentabr sentyabr", "oktabr oktyabr", "noyabr", "dekabr")
    | _index("январь января", "февраль февраля", "март марта", "апрель апреля", "май мая", "июнь июня",
             "июль июля", "август августа", "сентябрь сентября", "октябрь октября", "ноябрь ноября",
             "декабрь декабря")
    | _index("january jan", "february feb", "march mar", "april apr", "may", "june jun", "july jul",
             "august aug", "september sept sep", "october oct", "november nov", "december dec")
).items()}
MONTHS_SHORT = {  # faqat raqamdan keyin: "5 dek"
    lat(name): number for name, number in
    (("янв", 1), ("фев", 2), ("апр", 4), ("авг", 8), ("сент", 9), ("окт", 10), ("ноя", 11), ("noy", 11), ("дек", 12))
}
MARTA = lat("марта")  # ruscha "8 марта" (sana), o'zbekcha "3 marta" (necha marta)

# ---------- Kunlar va kun qismlari ----------

DAY_WORDS = {lat(word): days for word, days in {
    "bugun": 0, "bugungi": 0, "ertaga": 1, "ertangi": 1, "indinga": 2, "indin": 2,
    "сегодня": 0, "завтра": 1, "послезавтра": 2,
    "today": 0, "tonight": 0, "tomorrow": 1, "day after tomorrow": 2, "the day after tomorrow": 2,
}.items()}

MORNING, DAYTIME, EVENING, NIGHT, AM, PM = "morning", "daytime", "evening", "night", "am", "pm"
PERIODS = {lat(word): period for word, period in {
    "ertalab": MORNING, "tongda": MORNING, "tushdan keyin": DAYTIME, "kunduzi": DAYTIME,
    "kechqurun": EVENING, "kechki payt": EVENING, "kechasi": NIGHT, "tunda": NIGHT,
    "утром": MORNING, "с утра": MORNING, "днём": DAYTIME, "днем": DAYTIME, "после обеда": DAYTIME,
    "вечером": EVENING, "ночью": NIGHT,
    "in the morning": MORNING, "this morning": MORNING, "in the afternoon": DAYTIME,
    "this afternoon": DAYTIME, "in the evening": EVENING, "this evening": EVENING, "at night": NIGHT,
}.items()}
# Faqat soatdan keyin: "8 вечера", "3 часа дня" ("план дня" esa ish nomi)
HOUR_PARTS = {lat(word): period for word, period in {
    "утра": MORNING, "дня": DAYTIME, "вечера": EVENING, "ночи": NIGHT,
}.items()}
# Faqat kundan keyin yoki "every" bilan: "tomorrow morning" ("morning run" esa ish nomi)
DAY_PARTS = {"morning": MORNING, "afternoon": DAYTIME, "evening": EVENING, "night": NIGHT}

NOON = {lat("полдень"): 12, "noon": 12, "midday": 12, lat("полночь"): 24, "midnight": 24}

# ---------- Muddat: "30 daqiqadan keyin", "через час", "in 2 hours" ----------

NUMBERS_UZ = {
    "bir yarim": 1.5, "yarim": 0.5, "bir": 1, "ikki": 2, "uch": 3, "to'rt": 4, "besh": 5,
    "olti": 6, "yetti": 7, "sakkiz": 8, "to'qqiz": 9, "o'n besh": 15, "o'n": 10,
    "yigirma": 20, "o'ttiz": 30, "qirq": 40,
}
NUMBERS_RU = {lat(word): number for word, number in {
    "пол": 0.5, "полтора": 1.5, "полторы": 1.5, "один": 1, "одну": 1, "пару": 2, "два": 2, "две": 2, "три": 3,
    "четыре": 4, "пять": 5, "шесть": 6, "семь": 7, "восемь": 8, "девять": 9, "десять": 10,
    "пятнадцать": 15, "двадцать": 20, "тридцать": 30, "сорок": 40,
}.items()}
NUMBERS_EN = {
    "half an": 0.5, "a": 1, "an": 1, "one": 1, "a couple of": 2, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30,
    "forty": 40,
}
NUMBERS = NUMBERS_UZ | NUMBERS_RU | NUMBERS_EN

UNITS_UZ = {"daqiqa": 1, "daq": 1, "minut": 1, "min": 1, "soat": 60, "kun": 1440, "hafta": 10080}
UNITS_RU = {lat(word): minutes for words, minutes in {
    "минуту минуты минут мин": 1, "час часа часов ч": 60, "день дня дней": 1440, "неделю недели недель": 10080,
}.items() for word in words.split()}
UNITS_EN = {word: minutes for words, minutes in {
    "minute minutes min mins": 1, "hour hours hr hrs h": 60, "day days": 1440, "week weeks": 10080,
}.items() for word in words.split()}
UNIT_MINUTES = UNITS_UZ | UNITS_RU | UNITS_EN
