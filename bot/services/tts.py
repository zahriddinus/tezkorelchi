"""Ish nomini ovozga aylantirish (Microsoft Edge ovozlari, bepul, kalitsiz).

Bu norasmiy xizmat va istalgan payt ishlamay qolishi mumkin. Shuning uchun xato bo'lsa
None qaytadi, eslatma esa oddiy matn bo'lib ketaveradi.
"""

import asyncio
import logging
import time

import edge_tts

logger = logging.getLogger(__name__)

VOICES = {  # kalit -> (Microsoft nomi, tugmadagi nomi)
    "madina": ("uz-UZ-MadinaNeural", "👩 Ayol ovozi"),
    "sardor": ("uz-UZ-SardorNeural", "👨 Erkak ovozi"),
}
TIMEOUT = 10  # soniya
PAUSE_AFTER_ERROR = 300  # xizmat ishlamasa, boshqa eslatmalarni ushlab turmaslik uchun

_paused_until = 0.0


async def _synthesize(text: str, voice: str) -> bytes:
    audio = bytearray()
    async for chunk in edge_tts.Communicate(text, voice).stream():
        if chunk["type"] == "audio":
            audio += chunk["data"]
    return bytes(audio)


async def speak_task(title: str, voice: str) -> bytes | None:
    """Ish nomini ikki marta o'qigan mp3. Ovoz o'chirilgan yoki xizmat ishlamasa None."""
    global _paused_until
    if voice not in VOICES or time.monotonic() < _paused_until:
        return None
    if not any(ch.isalnum() for ch in title):  # faqat emoji: o'qiydigan narsa yo'q
        return None

    phrase = f"{title.strip().rstrip('.!?')} vaqti keldi."
    try:
        audio = await asyncio.wait_for(_synthesize(f"{phrase} {phrase}", VOICES[voice][0]), TIMEOUT)
        return audio or None
    except Exception as e:
        logger.warning("Ovoz tayyorlanmadi, matn yuboriladi: %r", e)
        _paused_until = time.monotonic() + PAUSE_AFTER_ERROR
        return None
