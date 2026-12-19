"""Bot qaysi gapni qanday tushunishi. Yangi gap qo'shilsa, shu ro'yxatga ham yoziladi.

Ishlatish:  python -m pytest -q
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from bot.services.parser import BadDateError, parse_task, parse_time, parse_when

NOW = datetime(2026, 12, 17, 15, 30, tzinfo=ZoneInfo("Asia/Tashkent"))  # payshanba

# (gap, ish nomi, vaqtlar "kun.oy soat:daqiqa")
DATED = [
    # oddiy
    ("Majlis ertaga 14:30", "Majlis", "18.12 14:30"),
    ("Majlis ertaga 14.30", "Majlis", "18.12 14:30"),
    ("Uyga borish ertaga 22:30 da", "Uyga borish", "18.12 22:30"),
    ("Dori ichish 21:00", "Dori ichish", "17.12 21:00"),
    ("Dori ichish 9:00", "Dori ichish", "18.12 09:00"),  # bugun o'tib ketgan
    ("Uchrashuv bor Direktor bilan soat 17:00", "Uchrashuv bor Direktor bilan", "17.12 17:00"),
    ("Majlis indinga 10:00", "Majlis", "19.12 10:00"),
    ("Ertangi soat 14:30 da doktorga borish.", "Doktorga borish", "18.12 14:30"),  # ovozdan
    ("Bugungi majlis 18:00", "Majlis", "17.12 18:00"),
    # hafta kunlari
    ("Majlis dushanba 10:00", "Majlis", "21.12 10:00"),
    ("Majlis dushanba kuni soat 10:00 da", "Majlis", "21.12 10:00"),
    ("Majlis payshanba 18:00", "Majlis", "17.12 18:00"),  # bugun, hali bor
    ("Majlis payshanba 10:00", "Majlis", "24.12 10:00"),  # bugun, o'tib ketgan
    ("Majlis yakshanba 10:00", "Majlis", "20.12 10:00"),
    ("Majlis shanba 10:00", "Majlis", "19.12 10:00"),
    ("Majlis kelasi juma 10:00", "Majlis", "25.12 10:00"),
    ("Majlis keyingi hafta seshanba 10:00", "Majlis", "22.12 10:00"),
    ("Majlis kelasi hafta 10:00", "Majlis", "24.12 10:00"),
    ("Juma namozi 13:00", "Juma namozi", "18.12 13:00"),
    # sanalar
    ("Tug'ilgan kun 25 dekabr 10:00", "Tug'ilgan kun", "25.12 10:00"),
    ("Tug'ilgan kun 25-dekabr 10:00", "Tug'ilgan kun", "25.12 10:00"),
    ("Tug'ilgan kun 25-dekabrda soat 10:00 da", "Tug'ilgan kun", "25.12 10:00"),
    ("Tug'ilgan kun dekabrning 25 kuni 10:00", "Tug'ilgan kun", "25.12 10:00"),
    ("To'y 5-yanvar 18:00", "To'y", "05.01 18:00"),  # keyingi yil
    ("To'y 5 may 2027 18:00", "To'y", "05.05 18:00"),
    ("Majlis 28.12 10:00", "Majlis", "28.12 10:00"),
    ("Majlis 28.12.2026 soat 10:00", "Majlis", "28.12 10:00"),
    ("Majlis 28-12 10:00", "Majlis", "28.12 10:00"),
    ("28.12 majlis 10:00", "Majlis", "28.12 10:00"),
    ("To'lov 20-sanada 10:00", "To'lov", "20.12 10:00"),
    ("To'lov 5-kuni 10:00", "To'lov", "05.01 10:00"),
    ("Majlis 25-dekabr juma 10:00", "Majlis", "25.12 10:00"),
    # vaqt gap boshida yoki o'rtasida
    ("Ertaga 14:30 da majlis", "Majlis", "18.12 14:30"),
    ("17:00 majlis", "Majlis", "17.12 17:00"),
    ("Dushanba kuni soat 9:00 da shifokorga borish", "Shifokorga borish", "21.12 09:00"),
    # og'zaki vaqt
    ("Majlis ertaga soat 3 da", "Majlis", "18.12 15:00"),
    ("Majlis ertaga soat 10 da", "Majlis", "18.12 10:00"),
    ("Majlis ertaga 15 da", "Majlis", "18.12 15:00"),
    ("Majlis ertaga soat 3 yarimda", "Majlis", "18.12 15:30"),
    ("Dori ichish ertalab 8 da", "Dori ichish", "18.12 08:00"),
    ("Kechqurun 8 da dori", "Dori", "17.12 20:00"),
    ("Dori ichish kechqurun soat 8 da", "Dori ichish", "17.12 20:00"),
    ("Dori ichish kechqurun 8:30 da", "Dori ichish", "17.12 20:30"),
    ("Dars ertaga tushdan keyin 3 da", "Dars", "18.12 15:00"),
    ("Uyg'onish ertaga ertalab 5 da", "Uyg'onish", "18.12 05:00"),
    ("Kino bugun kechasi 12 da", "Kino", "18.12 00:00"),
    ("Poyezd bugun tunda 2 da", "Poyezd", "17.12 02:00"),
    # nisbiy vaqt
    ("Choy ichish 30 daqiqadan keyin", "Choy ichish", "17.12 16:00"),
    ("2 soatdan keyin onamga telefon", "Onamga telefon", "17.12 17:30"),
    ("Yarim soatdan keyin dori", "Dori", "17.12 16:00"),
    ("Bir yarim soatdan so'ng chiqish", "Chiqish", "17.12 17:00"),
    ("Chiqish 1 soat 20 daqiqadan keyin", "Chiqish", "17.12 16:50"),
    ("Tahlil 3 kundan keyin 10:00", "Tahlil", "20.12 10:00"),
    # kirillcha
    ("Мажлис эртага 14:30", "Мажлис", "18.12 14:30"),
    ("Дори ичиш 30 дақиқадан кейин", "Дори ичиш", "17.12 16:00"),
    ("Туғилган кун 25-декабрь 10:00", "Туғилган кун", "25.12 10:00"),
    ("Мажлис якшанба соат 3 да", "Мажлис", "20.12 15:00"),
    ("Встреча завтра 14:30", "Встреча", "18.12 14:30"),
    # bir nechta vaqt
    ("Dori ertaga 8:00 va 20:00", "Dori", "18.12 08:00, 18.12 20:00"),
    ("Dori 8:00, 14:00 va 20:00", "Dori", "17.12 20:00, 18.12 08:00, 18.12 14:00"),
    # oraliq: boshlanishi olinadi, nomda qoladi
    ("Majlis ertaga 10:00-12:00", "Majlis 10:00-12:00", "18.12 10:00"),
    ("Majlis ertaga 10:00 dan 12:00 gacha", "Majlis 10:00 dan 12:00 gacha", "18.12 10:00"),
    # raqamlar sana yoki vaqt emas
    ("2.5 litr suv ichish 18:00", "2.5 litr suv ichish", "17.12 18:00"),
    ("Dori 1/2 tabletka 21:00", "Dori 1/2 tabletka", "17.12 21:00"),
    ("5 ta non olish 18:00", "5 ta non olish", "17.12 18:00"),
    ("2 soat yugurish 18:00", "2 soat yugurish", "17.12 18:00"),
    ("10-12 sinflar majlisi 18:00", "10-12 sinflar majlisi", "17.12 18:00"),
    ("5-sinfga kitob olish 18:00", "5-sinfga kitob olish", "17.12 18:00"),
    ("Dekabr hisoboti 18:00", "Dekabr hisoboti", "17.12 18:00"),
]

REPEATING = [
    ("Dori ichish har kuni 21:00", "Dori ichish", "daily", "17.12 21:00"),
    ("Dori har kuni 8:00 va 20:00", "Dori", "daily", "17.12 20:00, 18.12 08:00"),
    ("Har kuni ertalab 8 da dori ichish", "Dori ichish", "daily", "18.12 08:00"),
    ("Дори ичиш ҳар куни 21:00", "Дори ичиш", "daily", "17.12 21:00"),
    ("Hisobot har ish kuni 9:00", "Hisobot", "weekly:0,1,2,3,4", "18.12 09:00"),
    ("Ingliz tili har dushanba va juma 18:00", "Ingliz tili", "weekly:0,4", "18.12 18:00"),
    ("Juma namozi har juma 13:00", "Juma namozi", "weekly:4", "18.12 13:00"),
    ("Kvartira to'lovi har oy 5 10:00", "Kvartira to'lovi", "monthly:5", "05.01 10:00"),
    ("To'lov har oyning 31-kuni 10:00", "To'lov", "monthly:31", "31.12 10:00"),
]


def fmt(dues: list[datetime]) -> str:
    return ", ".join(f"{d:%d.%m %H:%M}" for d in dues)


@pytest.mark.parametrize(("text", "title", "dues"), DATED, ids=[c[0] for c in DATED])
def test_dated(text, title, dues):
    task = parse_task(text, NOW)
    assert (task.title, fmt(task.dues), task.repeat) == (title, dues, "")


@pytest.mark.parametrize(("text", "title", "rule", "dues"), REPEATING, ids=[c[0] for c in REPEATING])
def test_repeating(text, title, rule, dues):
    task = parse_task(text, NOW)
    assert (task.title, task.repeat, fmt(task.dues)) == (title, rule, dues)


@pytest.mark.parametrize(("text", "title", "day"), [
    ("Majlis ertaga", "Majlis", "18.12"),
    ("Majlis dushanba kuni", "Majlis", "21.12"),
    ("Non olish bugun kechqurun", "Non olish", "17.12"),
    ("Tug'ilgan kun 25-dekabr", "Tug'ilgan kun", "25.12"),
    ("Majlis 10.12", "Majlis", "10.12"),  # sana: vaqt deb taxmin qilinmaydi
    ("Dori ichish har kuni", "Dori ichish", "17.12"),
])
def test_day_without_time(text, title, day):
    task = parse_task(text, NOW)
    assert (task.title, task.dues, f"{task.day:%d.%m}") == (title, [], day)


@pytest.mark.parametrize("text", [
    "Non olish", "Ertalab yugurish", "5 ta tuxum olish", "Soat 2 ta olish", "Kitob o'qish 10 bet", "Shanbalik",
])
def test_plain_title(text):
    task = parse_task(text, NOW)
    assert (task.title, task.dues, task.day, task.repeat) == (text, [], None, "")


@pytest.mark.parametrize("text", [
    "Majlis 31-fevral 10:00", "Majlis ertaga dushanba 10:00", "Majlis 25-dekabr 26-dekabr 10:00",
    "Majlis dushanba yoki juma 10:00",
])
def test_bad_date(text):
    with pytest.raises(BadDateError):
        parse_task(text, NOW)


@pytest.mark.parametrize("text", ["har kuni 21:00", "ertaga 10:00", "30 daqiqadan keyin"])
def test_no_title(text):
    assert parse_task(text, NOW).title == ""


@pytest.mark.parametrize(("text", "expected"), [
    ("14:30", (14, 30)), ("14.30", (14, 30)), ("14 30", (14, 30)), ("1430", (14, 30)), ("9:05", (9, 5)),
    ("18", (18, 0)), ("6", (6, 0)), ("soat 14:30", (14, 30)), ("14:30 da", (14, 30)),
    ("soat 3 da", (15, 0)), ("kechqurun 8", (20, 0)), ("ertalab 7 da", (7, 0)), ("соат 14:30", (14, 30)),
    ("25:70", None), ("24", None), ("abc", None), ("8:00 va 20:00", None), ("14:30 majlis", None),
])
def test_parse_time(text, expected):
    assert parse_time(text) == expected


def test_relative_rounds_up():
    now = NOW.replace(second=45)
    assert fmt(parse_task("Choy 1 daqiqadan keyin", now).dues) == "17.12 15:32"


@pytest.mark.parametrize(("text", "expected"), [
    ("28.12", "28.12"), ("28/12", "28.12"), ("28.12.2026", "28.12"), ("ertaga", "18.12"), ("dushanba", "21.12"),
    ("25-dekabr", "25.12"), ("эртага", "18.12"), ("ertaga 14:30", "18.12 14:30"),
    ("30 daqiqadan keyin", "17.12 16:00"), ("31.02", None), ("bilmayman", None), ("ertaga majlis", None),
])
def test_parse_when(text, expected):
    when = parse_when(text, NOW)
    result = when and (fmt(when.dues) or f"{when.day:%d.%m}")
    assert result == expected
