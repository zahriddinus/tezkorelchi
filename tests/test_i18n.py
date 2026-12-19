"""Tarjimalar to'liqligi: har bir tilda bir xil kalit, bir xil {o'zgaruvchi} va bir xil HTML teglar."""

import re
from datetime import datetime, timedelta
from pathlib import Path
from string import Formatter
from zoneinfo import ZoneInfo

import pytest

from bot.i18n import LANGUAGES, LOCALES, detect_lang, set_lang, t, t_in
from bot.services.parser import parse_task
from bot.utils import recurrence
from bot.utils.timeutils import fmt_date, human_offset

UZ = LOCALES["uz"]
OTHERS = [lang for lang in LOCALES if lang != "uz"]


def _forms(text) -> list[str]:
    return list(text) if isinstance(text, tuple) else [text]


def _fields(text: str) -> set[str]:
    return {name for _, name, _, _ in Formatter().parse(text) if name}


@pytest.fixture(autouse=True)
def _reset_lang():
    yield
    set_lang("uz")


def test_languages_match():
    assert set(LANGUAGES) == set(LOCALES)


@pytest.mark.parametrize("lang", OTHERS)
def test_same_keys(lang):
    assert set(LOCALES[lang]) == set(UZ)


@pytest.mark.parametrize("lang", OTHERS)
@pytest.mark.parametrize("key", UZ)
def test_same_shape(lang, key):
    source, translated = UZ[key], LOCALES[lang][key]
    if key == "commands":  # buyruq nomi tilga qarab: /fikr va /feedback
        assert len(source) == len(translated)
    elif isinstance(source, dict):
        assert set(source) == set(translated)
    elif isinstance(source, list):
        assert len(source) == len(translated)
    else:
        for form in _forms(translated):
            assert _fields(form) == _fields(_forms(source)[0])
            assert sorted(re.findall(r"</?\w+>", form)) == sorted(re.findall(r"</?\w+>", _forms(source)[0]))


@pytest.mark.parametrize("lang", LOCALES)
def test_telegram_limits(lang):
    texts = LOCALES[lang]
    assert len(texts["short_description"]) <= 120
    assert len(texts["description"]) <= 512
    assert len(texts["menu_placeholder"]) <= 64
    for key in ("assigned_only", "stale_button", "voice_retry_late", "edit_impossible", "edit_passed", "task_not_found", "pick_offset_alert"):
        assert len(texts[key]) <= 200  # tugma bosilganda chiqadigan oyna
    assert not any("—" in form for text in texts.values() if isinstance(text, (str, tuple)) for form in _forms(text)
                   if text != texts["help"])


def test_every_key_exists_and_is_used():
    code = "\n".join(
        path.read_text(encoding="utf-8") for path in Path("bot").rglob("*.py") if "locales" not in path.parts
    )
    used = set(re.findall(r"""\bt(?:_in)?\(\s*(?:lang,\s*)?["'](\w+)["']""", code))
    assert used <= set(UZ), used - set(UZ)
    unused = {key for key in UZ if not re.search(rf"""["']{key}["']""", code)}
    by_kind = {f"{name}_{kind}" for name in ("digest_about", "row") for kind in ("morning", "evening")}
    assert unused <= by_kind  # t(f"digest_about_{kind}")


@pytest.mark.parametrize("lang", LOCALES)
def test_examples_in_texts_are_understood(lang):
    """Bot yordamda ko'rsatgan har bir misolni o'zi ham tushunishi kerak."""
    now = datetime(2026, 12, 17, 15, 30, tzinfo=ZoneInfo("Asia/Tashkent"))
    texts = LOCALES[lang]
    examples = re.findall(r"• <code>(.+?)</code>", texts["help"])
    examples += re.findall("«(.+?)»", texts["description"])[:2] + [texts["menu_placeholder"].split(": ")[1]]
    assert len(examples) == 10
    for example in examples:
        task = parse_task(example, now, lang)
        assert task.title and len(task.dues) == 1, example
        assert not re.search(r"\d", task.title), example


def test_plurals():
    days = [t_in("ru", "days", n=n) for n in (1, 2, 5, 11, 12, 21, 22, 25)]
    assert days == ["1 день", "2 дня", "5 дней", "11 дней", "12 дней", "21 день", "22 дня", "25 дней"]
    assert [t_in("en", "hours", n=n) for n in (1, 2)] == ["1 hour", "2 hours"]


@pytest.mark.parametrize(("lang", "expected"), [
    ("uz", ["Ertaga", "25-dekabr", "5-yanvar 2027", "1 soat 30 daqiqa", "Har dushanba, juma"]),
    ("ru", ["Завтра", "25 декабря", "5 января 2027", "1 час 30 минут", "По понедельникам, пятницам"]),
    ("en", ["Tomorrow", "25 December", "5 January 2027", "1 hour 30 minutes", "Every Monday, Friday"]),
])
def test_dates(lang, expected):
    set_lang(lang)
    today = datetime(2026, 12, 17).date()
    dates = [fmt_date(today + timedelta(days=n), today) for n in (1, 8, 19)]
    assert [*dates, human_offset(90), recurrence.label("weekly:0,4")] == expected


def test_detect_lang():
    assert [detect_lang(code) for code in ("ru", "en-US", "uz", "de", None)] == ["ru", "en", "uz", "uz", "uz"]


def test_unknown_lang_falls_back():
    set_lang("xx")
    assert t("today") == "Bugun"
