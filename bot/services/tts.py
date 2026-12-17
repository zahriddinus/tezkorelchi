"""Ish nomini ovozga aylantirish (Microsoft Edge ovozlari, bepul, kalitsiz).

Bu norasmiy xizmat va istalgan payt ishlamay qolishi mumkin. Shuning uchun xato bo'lsa
None qaytadi, eslatma esa oddiy matn bo'lib ketaveradi.
"""

import asyncio
import logging
import re
import time
from collections import OrderedDict

import edge_tts
from edge_tts.exceptions import NoAudioReceived

logger = logging.getLogger(__name__)

VOICES = {  # kalit -> (Microsoft nomi, tugmadagi nomi)
    "madina": ("uz-UZ-MadinaNeural", "👩 Madina"),
    "sardor": ("uz-UZ-SardorNeural", "👨 Sardor"),
}
TIMEOUT = 10  # soniya
PAUSE_AFTER_ERROR = 300  # xizmat ishlamasa, boshqa eslatmalarni ushlab turmaslik uchun
CACHE_SIZE = 50  # har biri ~30-50 KB

# O'zbekcha ovozlar kirillchani o'qiy olmaydi, shuning uchun lotinchaga o'giramiz
CYRILLIC = dict(zip(
    "абвгдёжзийклмнопрстуфхцчшъыьэюяўқғҳщ",
    ["a", "b", "v", "g", "d", "yo", "j", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t",
     "u", "f", "x", "s", "ch", "sh", "ʼ", "i", "", "e", "yu", "ya", "oʻ", "q", "gʻ", "h", "sh"],
    strict=True,
))

_paused_until = 0.0
_cache: OrderedDict[tuple[str, str], bytes] = OrderedDict()  # takroriy eslatmalar darrov ketishi uchun


def _to_latin(text: str) -> str:
    # "е" so'z boshida va unlidan keyin "ye" (ер -> yer), boshqa joyda "e" (келди -> keldi)
    text = re.sub(r"(?<![^\W\d_])е|(?<=[аоуиэяюёўеъь])е", "ye", text, flags=re.IGNORECASE)
    text = re.sub("е", "e", text, flags=re.IGNORECASE)
    return re.sub("[а-яёўқғҳ]", lambda m: CYRILLIC.get(m[0].lower(), ""), text, flags=re.IGNORECASE)


def speech_text(title: str) -> str | None:
    """Ovoz o'qiydigan matn. O'qiydigan narsa bo'lmasa (masalan, faqat emoji) None."""
    title = _to_latin(title)
    title = re.sub(r"https?://\S+", " ", title)
    title = re.sub(r"(?<=[oOgG])[`´'’‘ʼ]", "ʻ", title)  # o`g`il, o'g'il -> oʻgʻil
    title = re.sub(r"[^\w\s.,:;!?%+\-/()ʻʼ'’]|_", " ", title)  # emoji va bezaklar
    title = re.sub(r"\s+", " ", title).strip(" .,:;!?-")
    if not any(ch.isalnum() for ch in title):
        return None

    # "Majlis", "Dori ichish", "Direktor bilan uchrashuv" + "vaqti keldi" tabiiy eshitiladi,
    # "Uchrashuv bor Direktor bilan" kabi gaplarda esa "vaqti keldi" oldinga chiqadi
    if " " not in title or title.lower().endswith(("sh", "uv")):
        phrase = f"{title} vaqti keldi."
    else:
        phrase = f"Vaqti keldi! {title}."
    return f"{phrase} {phrase}"


async def _synthesize(text: str, voice: str) -> bytes:
    audio = bytearray()
    async for chunk in edge_tts.Communicate(text, voice).stream():
        if chunk["type"] == "audio":
            audio += chunk["data"]
    return bytes(audio)


async def speak_task(title: str, voice: str) -> bytes | None:
    """Ish nomini ikki marta o'qigan mp3. Ovoz o'chirilgan yoki xizmat ishlamasa None."""
    global _paused_until
    if voice not in VOICES:
        return None
    text = speech_text(title)
    if text is None:
        return None

    key = (text, voice)
    if key in _cache:
        _cache.move_to_end(key)
        return _cache[key]
    if time.monotonic() < _paused_until:
        return None

    try:
        audio = await asyncio.wait_for(_synthesize(text, VOICES[voice][0]), TIMEOUT)
        _cache[key] = audio
        if len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
        return audio
    except NoAudioReceived:  # shu matnni o'qiy olmadi, xizmatning o'zi ishlayapti
        logger.info("Ovoz bu ish nomini o'qiy olmadi")
        return None
    except Exception as e:
        logger.warning("Ovoz tayyorlanmadi, matn yuboriladi: %r", e)
        _paused_until = time.monotonic() + PAUSE_AFTER_ERROR
        return None
