"""Faqat admin (ADMIN_ID) uchun buyruqlar. Boshqalarga bu buyruqlar umuman javob bermaydi."""

import logging
from datetime import timedelta

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import Config
from bot.db import repo
from bot.db.models import User
from bot.services import usage
from bot.services.backup import send_backup
from bot.utils.timeutils import local_now, to_utc

logger = logging.getLogger(__name__)

router = Router(name="admin")


def setup_admin_filter(config: Config) -> None:
    """Router'ni faqat admin xabarlariga javob beradigan qiladi."""
    admin_id = config.admin_id if config.admin_id is not None else -1
    router.message.filter(F.from_user.id == admin_id)


@router.message(Command("stats"))
async def cmd_stats(message: Message, session: AsyncSession, user: User, config: Config) -> None:
    # "Bugun" va "hafta" adminning vaqt zonasi bo'yicha hisoblanadi
    now = local_now(user.timezone)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = day_start - timedelta(days=day_start.weekday())  # dushanbadan
    s = await repo.get_stats(session, to_utc(day_start), to_utc(week_start))
    voice = await repo.get_counter(session, "voice", usage.google_day())

    await message.answer(
        f"📊 <b>Statistika</b> <i>({now:%d.%m.%Y %H:%M})</i>\n\n"
        "👥 <b>Foydalanuvchilar</b>\n"
        f"   Jami: <b>{s['users_total']}</b>\n"
        f"   Bugun qo'shildi: {s['users_today']}\n"
        f"   Shu hafta: {s['users_week']}\n"
        f"   Faol ishi borlar: {s['users_with_tasks']}\n"
        f"   Guruhlar: {s['groups']}\n\n"
        "📌 <b>Ishlar</b>\n"
        f"   Faol: <b>{s['tasks_active']}</b> (shundan vaqti o'tgan: {s['tasks_overdue']})\n"
        f"   Bajarilgan: {s['tasks_done']}\n"
        f"   Bugun qo'shildi: {s['tasks_today']}\n"
        f"   Shu hafta: {s['tasks_week']}\n\n"
        "🔔 <b>Eslatmalar</b>\n"
        f"   Bugun yuborildi: {s['reminders_sent_today']}\n"
        f"   Navbatda: {s['reminders_pending']}\n\n"
        "🎤 <b>Ovozli xabarlar</b> <i>(Google kuni)</i>\n"
        f"   Bugun: {voice} / ~{config.gemini_daily_limit}"
    )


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
