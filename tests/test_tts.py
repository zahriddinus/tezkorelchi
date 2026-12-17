import asyncio

import pytest

from bot.i18n import LOCALES
from bot.services import tts


@pytest.fixture(autouse=True)
def _clean():
    tts._cache.clear()
    tts._paused_until.clear()


def test_every_voice_has_every_language():
    for voice, by_lang in tts.VOICES.items():
        assert set(by_lang) == set(LOCALES)
        assert all(voice in texts["voices"] for texts in LOCALES.values())


def test_phrases():
    assert tts.speech_text("Dori ichish", "uz") == "Dori ichish vaqti keldi. Dori ichish vaqti keldi."
    assert tts.speech_text("К врачу", "ru") == "Пора! К врачу. Пора! К врачу."
    assert tts.speech_text("Buy bread 🍞", "en") == "It's time! Buy bread. It's time! Buy bread."
    assert tts.speech_text("🍞", "ru") is None


def test_broken_voice_does_not_stop_others(monkeypatch):
    async def synthesize(text, voice):
        if voice == tts.VOICES["sardor"]["ru"]:
            raise OSError("ishlamayapti")
        return b"audio"

    monkeypatch.setattr(tts, "_synthesize", synthesize)

    async def scenario():
        return [await tts.speak_task("Non", voice, "ru") for voice in ("sardor", "madina")]

    assert asyncio.run(scenario()) == [None, b"audio"]
