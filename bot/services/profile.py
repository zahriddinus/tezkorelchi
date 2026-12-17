"""Botning Telegram'dagi profili: buyruqlar menyusi va tavsiflar.

Har ishga tushganda o'rnatiladi, shuning uchun matnni shu yerda o'zgartirib
push qilish kifoya: BotFather'ga kirish shart emas.
(Bot rasmi bir marta setMyProfilePhoto orqali qo'yilgan, bu yerda o'zgartirilmaydi.)
"""

import logging

from aiogram import Bot
from aiogram.types import BotCommand, BotCommandScopeChat

from bot.config import Config

logger = logging.getLogger(__name__)

COMMANDS = [
    BotCommand(command="new", description="➕ Yangi ish"),
    BotCommand(command="tasks", description="📋 Ishlarim"),
    BotCommand(command="today", description="📅 Bugungi ishlar"),
    BotCommand(command="settings", description="⚙️ Sozlamalar"),
    BotCommand(command="help", description="📖 Yordam"),
    BotCommand(command="cancel", description="❌ Bekor qilish"),
]

# Faqat adminning menyusida ko'rinadi
ADMIN_COMMANDS = [
    BotCommand(command="stats", description="📊 Statistika"),
    BotCommand(command="backup", description="💾 Zaxira nusxa"),
]

# Profilda va havola ulashilganda ko'rinadi (120 belgigacha)
SHORT_DESCRIPTION = (
    "⏰ Ishlaringizni vaqtida eslatib turaman. "
    "Nima qilishni va qachonligini yozing, qolganini menga qo'yib bering!"
)

# Bo'sh chatda "Bu bot nima qila oladi?" ostida ko'rinadi (512 belgigacha)
DESCRIPTION = (
    "⏰ Ishlaringizni unutmaslik uchun eslatma bot.\n\n"
    "✍️ Shunchaki yozing: «Doktorga borish ertaga 14:30»\n"
    "🔄 Yoki: «Dori ichish har kuni 21:00»\n"
    "🔔 2 soat, 1 soat, 15 daqiqa oldin va aynan vaqtida eslataman\n"
    "✏️ Ishlarni tahrirlash, ro'yxat va bugungi rejalar\n"
    "🌍 Istalgan vaqt zonasi\n\n"
    "🔒 Ishlaringiz faqat eslatma yuborish uchun saqlanadi.\n\n"
    "Boshlash uchun «Start» ni bosing 👇"
)


async def setup_bot_profile(bot: Bot, config: Config) -> None:
    """Xato bo'lsa ham bot ishga tushaveradi: profil ikkinchi darajali narsa."""
    try:
        await bot.set_my_commands(COMMANDS)
        if config.admin_id:
            await bot.set_my_commands(
                COMMANDS + ADMIN_COMMANDS, scope=BotCommandScopeChat(chat_id=config.admin_id)
            )
        await bot.set_my_short_description(SHORT_DESCRIPTION)
        await bot.set_my_description(DESCRIPTION)
    except Exception:
        logger.exception("Bot profilini o'rnatib bo'lmadi")
