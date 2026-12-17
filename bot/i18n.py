"""Bot tillari. Matnlar: bot/locales/<til>.py, hamma faylda bir xil kalitlar (tests/test_i18n.py tekshiradi).

Joriy til har bir so'rov uchun alohida saqlanadi: handlerlarda uni DbMiddleware o'rnatadi,
fon jarayonlarida esa xabar yasashdan oldin set_lang(user.language) chaqiriladi.

Yangi til qo'shish: locales/ ga fayl, LOCALES va LANGUAGES ga qator, _plural_form ga ko'plik qoidasi.
"""

from contextvars import ContextVar
from typing import Any

from bot.locales import en, ru, uz

DEFAULT_LANG = "uz"
LOCALES: dict[str, dict[str, Any]] = {"uz": uz.TEXTS, "ru": ru.TEXTS, "en": en.TEXTS}
LANGUAGES = {"uz": "🇺🇿 O'zbekcha", "ru": "🇷🇺 Русский", "en": "🇬🇧 English"}

_current: ContextVar[str] = ContextVar("lang", default=DEFAULT_LANG)


def set_lang(lang: str) -> None:
    _current.set(lang if lang in LOCALES else DEFAULT_LANG)


def get_lang() -> str:
    return _current.get()


def detect_lang(language_code: str | None) -> str:
    """Yangi foydalanuvchi tili: Telegram ilovasining tili ('ru', 'en-US')."""
    code = (language_code or "").split("-")[0].lower()
    return code if code in LOCALES else DEFAULT_LANG


def _plural_form(lang: str, n: int) -> int:
    """Ko'plik shakli: ru (1 день, 2 дня, 5 дней), en (1 day, 2 days)."""
    if lang == "ru":
        if n % 10 == 1 and n % 100 != 11:
            return 0
        return 1 if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else 2
    return 0 if n == 1 else 1


def t_in(lang: str, key: str, **values: Any) -> Any:
    text = LOCALES[lang][key]
    if isinstance(text, tuple):  # ko'plik shakllari, `n` bo'yicha tanlanadi
        text = text[_plural_form(lang, values["n"])]
    return text.format(**values) if values else text


def t(key: str, **values: Any) -> Any:
    """Joriy tildagi matn. Ro'yxat va lug'atlar (oylar, kunlar) o'zicha qaytadi."""
    return t_in(get_lang(), key, **values)


def variants(key: str) -> set[str]:
    """Matnning hamma tildagi ko'rinishi: pastki menyu tugmasi til almashgandan keyin ham taniladi."""
    return {texts[key] for texts in LOCALES.values()}
