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

from bot.utils.latin import to_latin

logger = logging.getLogger(__name__)

VOICES = {  # kalit -> til -> Microsoft nomi. Tugmadagi nomlari locales/ da ("voices")
    # Ruscha erkak ovozi: ru-RU-DmitryNeural 2026-yil dekabrda Microsoft tomonida ishlamay qolgan
    "madina": {"uz": "uz-UZ-MadinaNeural", "ru": "ru-RU-SvetlanaNeural", "en": "en-US-JennyNeural"},
    "sardor": {"uz": "uz-UZ-SardorNeural", "ru": "en-US-BrianMultilingualNeural", "en": "en-US-GuyNeural"},
}
TIMEOUT = 10  # soniya
PAUSE_AFTER_ERROR = 300  # ovoz ishlamasa, boshqa eslatmalarni ushlab turmaslik uchun
CACHE_SIZE = 50  # har biri ~30-50 KB

_paused_until: dict[str, float] = {}  # ovoz -> vaqt: bittasi buzilsa, qolganlari ishlayveradi
_cache: OrderedDict[tuple[str, str], bytes] = OrderedDict()  # takroriy eslatmalar darrov ketishi uchun


def speech_lang(title: str, lang: str) -> str:
    """Inglizcha ovoz kirillchani o'qiy olmaydi: unday nomni ruscha ovoz o'qiydi."""
    return "ru" if lang == "en" and re.search("[а-яё]", title, re.IGNORECASE) else lang


def speech_text(title: str, lang: str) -> str | None:
    """Ovoz o'qiydigan matn. O'qiydigan narsa bo'lmasa (masalan, faqat emoji) None."""
    if lang == "uz":  # o'zbekcha ovozlar kirillchani o'qiy olmaydi
        title = to_latin(title)
    title = re.sub(r"https?://\S+", " ", title)
    title = re.sub(r"(?<=[oOgG])[`´'’‘ʼ]", "ʻ", title)  # o`g`il, o'g'il -> oʻgʻil
    title = re.sub(r"[^\w\s.,:;!?%+\-/()ʻʼ'’]|_", " ", title)  # emoji va bezaklar
    title = re.sub(r"\s+", " ", title).strip(" .,:;!?-")
    if not any(ch.isalnum() for ch in title):
        return None

    if lang != "uz":
        phrase = f"Пора! {title}." if lang == "ru" else f"It's time! {title}."
        return f"{phrase} {phrase}"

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


async def speak_task(title: str, voice: str, lang: str) -> bytes | None:
    """Ish nomini ikki marta o'qigan mp3. Ovoz o'chirilgan yoki xizmat ishlamasa None."""
    if voice not in VOICES:
        return None
    lang = speech_lang(title, lang)
    text = speech_text(title, lang)
    if text is None:
        return None

    voice_id = VOICES[voice][lang]
    key = (text, voice_id)
    if key in _cache:
        _cache.move_to_end(key)
        return _cache[key]
    if time.monotonic() < _paused_until.get(voice_id, 0):
        return None

    try:
        audio = await asyncio.wait_for(_synthesize(text, voice_id), TIMEOUT)
        _cache[key] = audio
        if len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
        return audio
    except NoAudioReceived:  # shu matnni o'qiy olmadi, xizmatning o'zi ishlayapti
        logger.info("Ovoz bu ish nomini o'qiy olmadi")
        return None
    except Exception as e:
        logger.warning("Ovoz tayyorlanmadi, matn yuboriladi: %r", e)
        _paused_until[voice_id] = time.monotonic() + PAUSE_AFTER_ERROR
        return None
