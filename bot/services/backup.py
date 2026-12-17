"""Bazaning zaxira nusxasini adminga Telegram orqali yuborish.

Server o'chib ketsa ham zaxira adminning Telegram'ida saqlanib qoladi.
Har kuni BACKUP_HOUR_UTC da avtomatik yuboriladi, /backup buyrug'i bilan esa istalgan payt.
"""

import asyncio
import logging
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

from aiogram import Bot
from aiogram.types import FSInputFile

from bot.utils.timeutils import utcnow

logger = logging.getLogger(__name__)

BACKUP_HOUR_UTC = 3  # 08:00 Toshkent vaqti


def _make_snapshot(db_path: str, out_path: Path) -> tuple[int, int]:
    """Bot ishlab turgan paytda ham to'g'ri nusxa oladi (sqlite backup API)."""
    # closing(): "with sqlite3.connect()" ulanishni yopmaydi, faqat commit qiladi
    with closing(sqlite3.connect(db_path)) as src, closing(sqlite3.connect(out_path)) as dst:
        src.backup(dst)
        users = dst.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        tasks = dst.execute("SELECT COUNT(*) FROM tasks WHERE status = 'active'").fetchone()[0]
    return users, tasks


async def send_backup(bot: Bot, db_path: str, chat_id: int, silent: bool = True) -> None:
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / f"tezkorelchi-{stamp}.db"
        users, tasks = await asyncio.to_thread(_make_snapshot, db_path, out)
        await bot.send_document(
            chat_id,
            FSInputFile(out),
            caption=(
                f"💾 <b>Zaxira nusxa</b>\n"
                f"👥 Foydalanuvchilar: {users}\n"
                f"📌 Faol ishlar: {tasks}\n\n"
                "<i>Server yo'qolsa, shu fayldan tiklanadi.</i>"
            ),
            disable_notification=silent,
        )


def _seconds_until_next_run(now: datetime) -> float:
    run = now.replace(hour=BACKUP_HOUR_UTC, minute=0, second=0, microsecond=0)
    if run <= now:
        run += timedelta(days=1)
    return (run - now).total_seconds()


async def backup_loop(bot: Bot, db_path: str, admin_id: int) -> None:
    logger.info("Kunlik zaxira yoqildi: har kuni %02d:00 UTC da adminga yuboriladi", BACKUP_HOUR_UTC)
    while True:
        await asyncio.sleep(_seconds_until_next_run(utcnow()))
        try:
            await send_backup(bot, db_path, admin_id)
            logger.info("Zaxira nusxa adminga yuborildi")
        except Exception:
            logger.exception("Zaxira nusxani yuborib bo'lmadi")
        await asyncio.sleep(60)  # soat biroz oldin uyg'otsa ham, bir kunda ikki marta yuborilmasin
