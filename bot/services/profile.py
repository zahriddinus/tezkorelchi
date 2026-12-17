"""Botning Telegram'dagi profili: buyruqlar menyusi va tavsiflar.

Har ishga tushganda o'rnatiladi, shuning uchun matnni bot/locales/ da o'zgartirib
push qilish kifoya: BotFather'ga kirish shart emas.
(Bot rasmi bir marta setMyProfilePhoto orqali qo'yilgan, bu yerda o'zgartirilmaydi.)
"""

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BotCommand, BotCommandScopeChat

from bot.config import Config
from bot.i18n import DEFAULT_LANG, LOCALES, t_in

logger = logging.getLogger(__name__)

def _commands(lang: str) -> list[BotCommand]:
    return [BotCommand(command=name, description=text) for name, text in t_in(lang, "commands").items()]


# Faqat adminning menyusida ko'rinadi
ADMIN_COMMANDS = [
    BotCommand(command="stats", description="📊 Statistika"),
    BotCommand(command="backup", description="💾 Zaxira nusxa"),
]


async def set_chat_commands(bot: Bot, config: Config, user_id: int, lang: str) -> None:
    """Bitta foydalanuvchining menyusi: bot tili Telegram ilovasining tilidan farq qilishi mumkin."""
    commands = _commands(lang) + (ADMIN_COMMANDS if user_id == config.admin_id else [])
    try:
        await bot.set_my_commands(commands, scope=BotCommandScopeChat(chat_id=user_id))
    except TelegramAPIError:
        logger.warning("Buyruqlar menyusini o'rnatib bo'lmadi", exc_info=True)


async def setup_bot_profile(bot: Bot, config: Config, admin_lang: str) -> None:
    """Xato bo'lsa ham bot ishga tushaveradi: profil ikkinchi darajali narsa."""
    try:
        for lang in LOCALES:
            # Asosiy til tilsiz o'rnatiladi: Telegram'i boshqa tilda bo'lganlarga ham shu ko'rinadi
            code = None if lang == DEFAULT_LANG else lang
            await bot.set_my_commands(_commands(lang), language_code=code)
            await bot.set_my_short_description(t_in(lang, "short_description"), language_code=code)
            await bot.set_my_description(t_in(lang, "description"), language_code=code)
        if config.admin_id:
            await set_chat_commands(bot, config, config.admin_id, admin_lang)
    except Exception:
        logger.exception("Bot profilini o'rnatib bo'lmadi")
