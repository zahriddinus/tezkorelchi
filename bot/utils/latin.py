"""O'zbek kirillchasini lotinchaga o'girish (matnni tushunish va ovoz uchun)."""

from collections.abc import Iterator

CYRILLIC = dict(zip(
    "абвгдёжзийклмнопрстуфхцчшъыьэюяўқғҳщ",
    ["a", "b", "v", "g", "d", "yo", "j", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t",
     "u", "f", "x", "s", "ch", "sh", "ʼ", "i", "", "e", "yu", "ya", "oʻ", "q", "gʻ", "h", "sh"],
    strict=True,
))
_VOWELS = set("аоуиэяюёўеъь")
_APOSTROPHES = set("`´'’‘ʼʻ")


def _convert(text: str) -> Iterator[str]:
    """Har bir belgining lotincha ko'rinishi. Kirillcha bo'lmagan belgilar o'zgarmaydi."""
    previous = ""
    for char in text:
        low = char.lower()
        if low == "е":  # so'z boshida va unlidan keyin "ye" (ер -> yer), boshqa joyda "e" (келди -> keldi)
            yield "ye" if not previous.isalpha() or previous in _VOWELS else "e"
        else:
            yield CYRILLIC.get(low, char)
        previous = low


def to_latin(text: str) -> str:
    return "".join(_convert(text))


def normalize(text: str) -> tuple[str, list[int]]:
    """Qidirish uchun matn: lotincha, kichik harf, bir xil tutuq belgisi.

    Ikkinchi qiymat: natijadagi har bir belgi asl matnning qaysi belgisidan chiqqani.
    """
    result, origin = [], []
    for index, piece in enumerate(_convert(text)):
        for char in piece.lower():
            result.append("'" if char in _APOSTROPHES else char)
            origin.append(index)
    return "".join(result), origin
