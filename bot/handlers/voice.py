"""Ovozli xabar: matnga aylantiriladi va foydalanuvchi shuni yozgandek ishlanadi."""

from html import escape

from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import Message, Update
from aiogram.utils.chat_action import ChatActionSender

from bot.config import Config
from bot.i18n import t
from bot.services import stt

router = Router(name="voice")

MAX_SECONDS = 60


@router.message(F.voice)
async def voice_message(
    message: Message, bot: Bot, dispatcher: Dispatcher, config: Config, event_update: Update
) -> None:
    if not config.gemini_api_key:
        await message.answer(t("voice_unsupported"))
        return
    if message.voice.duration > MAX_SECONDS:
        await message.answer(t("voice_too_long", limit=MAX_SECONDS))
        return

    async with ChatActionSender.typing(chat_id=message.chat.id, bot=bot):
        audio = await bot.download(message.voice)
        text = await stt.transcribe(audio.read(), config.gemini_api_key, config.gemini_models)
    if text is None:
        await message.answer(t("voice_failed"))
        return
    text = text.lstrip("/ ")  # ovoz bilan buyruq berilmaydi
    if not text:
        await message.answer(t("voice_empty"))
        return

    await message.answer(t("voice_heard", text=escape(text)))
    # Matn oddiy xabar bo'lib qaytadan yuboriladi: hozirgi qadamga (nom, sana, soat) o'zi tushadi
    typed = message.model_copy(update={"voice": None, "text": text})
    await dispatcher.feed_update(bot, event_update.model_copy(update={"message": typed}))
