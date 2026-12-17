"""Ertalabki xulosa: bugungi ishlar ro'yxati, foydalanuvchi tanlagan soatda.

Bugunga ishi yo'q odamga xabar yuborilmaydi.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from html import escape

from aiogram import Bot
from aiogram.exceptions import (
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.db import repo
from bot.db.models import Task
from bot.keyboards.inline import digest_kb
from bot.utils.timeutils import to_local, to_utc, utcnow

logger = logging.getLogger(__name__)

CHECK_INTERVAL = 30  # soniya
WINDOW = 60  # daqiqa: bot o'chiq turgan bo'lsa, shuncha kechikib ham yuboriladi
MAX_LINES = 20
MAX_TITLE = 80


def digest_text(tasks: list[Task], overdue: int, tz: str, hour: int) -> str:
    greeting = "☀️ <b>Xayrli tong!</b>" if hour < 12 else "📅 <b>Salom!</b>"
    lines = [f"{greeting} Bugun {len(tasks)} ta ishingiz bor:\n"]
    for task in tasks[:MAX_LINES]:
        title = task.title if len(task.title) <= MAX_TITLE else task.title[:MAX_TITLE - 1] + "…"
        lines.append(f"🕑 <b>{to_local(task.due_at, tz):%H:%M}</b> — {escape(title)}")
    if len(tasks) > MAX_LINES:
        lines.append(f"… va yana {len(tasks) - MAX_LINES} ta")
    if overdue:
        lines.append(f"\n⚠️ Oldingi kunlardan bajarilmagan: {overdue} ta")
    return "\n".join(lines)


async def send_digests(bot: Bot, sessionmaker: async_sessionmaker, now: datetime | None = None) -> None:
    now = now or utcnow()
    async with sessionmaker() as session:
        for tz in await repo.get_timezones(session):
            local = to_local(now, tz)
            today = local.date().isoformat()
            day_start = local.replace(hour=0, minute=0, second=0, microsecond=0)
            start, end = to_utc(day_start), to_utc(day_start + timedelta(days=1))

            for user in await repo.get_digest_users(session, tz, local, WINDOW):
                # Yuborishdan oldin belgilanadi: bir kunda ikki marta ketmaydi
                await repo.set_digest_date(session, user, today)
                tasks = await repo.list_active_tasks_between(session, user.id, start, end)
                if not tasks:
                    continue
                overdue = await repo.count_overdue(session, user.id, start)
                try:
                    await bot.send_message(
                        user.id, digest_text(tasks, overdue, tz, local.hour), reply_markup=digest_kb()
                    )
                except TelegramForbiddenError:
                    logger.info("Foydalanuvchi %s botni bloklagan", user.id)
                except (TelegramRetryAfter, TelegramNetworkError, TelegramServerError) as e:
                    logger.warning("Ertalabki xulosa hozir ketmadi, qayta urinamiz: %s", e)
                    await repo.set_digest_date(session, user, "")
                    if isinstance(e, TelegramRetryAfter):
                        await asyncio.sleep(e.retry_after)
                    return
                except Exception:
                    logger.exception("Ertalabki xulosa yuborilmadi")
                await asyncio.sleep(0.05)  # Telegram limitlaridan oshmaslik uchun


async def digest_loop(bot: Bot, sessionmaker: async_sessionmaker) -> None:
    logger.info("Ertalabki xulosa yoqildi")
    while True:
        try:
            await send_digests(bot, sessionmaker)
        except Exception:
            logger.exception("Ertalabki xulosada xato")
        await asyncio.sleep(CHECK_INTERVAL)
