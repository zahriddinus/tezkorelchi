"""Faqat admin (ADMIN_ID) uchun buyruqlar. Boshqalarga bu buyruqlar umuman javob bermaydi."""

import logging

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import Message

from bot.config import Config
from bot.services.backup import send_backup

logger = logging.getLogger(__name__)

router = Router(name="admin")


def setup_admin_filter(config: Config) -> None:
    """Router'ni faqat admin xabarlariga javob beradigan qiladi."""
    admin_id = config.admin_id if config.admin_id is not None else -1
    router.message.filter(F.from_user.id == admin_id)


@router.message(Command("backup"))
async def cmd_backup(message: Message, bot: Bot, config: Config) -> None:
    if config.sqlite_path is None:
        await message.answer("Zaxira faqat SQLite baza uchun ishlaydi.")
        return
    try:
        await send_backup(bot, config.sqlite_path, message.chat.id, silent=False)
    except Exception:
        logger.exception("/backup xatosi")
        await message.answer("❌ Zaxira nusxani tayyorlab bo'lmadi. Server loglarini tekshiring.")
