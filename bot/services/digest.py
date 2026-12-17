"""Ertalabki xulosa (bugungi ishlar) va kechki xulosa (kun natijasi, ertangi ishlar).

Foydalanuvchi tanlagan vaqtda yuboriladi. Aytadigan gap bo'lmasa, xabar yuborilmaydi.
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
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from bot.db import repo
from bot.db.models import Task, User
from bot.keyboards.inline import digest_kb
from bot.utils.recurrence import next_due_utc
from bot.utils.timeutils import to_local, to_utc, utcnow

logger = logging.getLogger(__name__)

CHECK_INTERVAL = 30  # soniya
WINDOW = 60  # daqiqa: bot o'chiq turgan bo'lsa, shuncha kechikib ham yuboriladi
MAX_LINES = 15  # har bir ro'yxatda
MAX_TITLE = 60


def _task_lines(items: list[tuple[datetime, Task]], tz: str) -> list[str]:
    lines = []
    for due, task in items[:MAX_LINES]:
        title = task.title if len(task.title) <= MAX_TITLE else task.title[:MAX_TITLE - 1] + "…"
        lines.append(f"🕑 <b>{to_local(due, tz):%H:%M}</b> — {escape(title)}")
    if len(items) > MAX_LINES:
        lines.append(f"… va yana {len(items) - MAX_LINES} ta")
    return lines


def _with_due(tasks: list[Task]) -> list[tuple[datetime, Task]]:
    return [(t.due_at, t) for t in tasks]


def _day_bounds(now: datetime, tz: str) -> tuple[datetime, datetime, datetime]:
    """Bugun, ertaga va indin boshlanadigan vaqtlar (UTC)."""
    start = to_local(now, tz).replace(hour=0, minute=0, second=0, microsecond=0)
    return to_utc(start), to_utc(start + timedelta(days=1)), to_utc(start + timedelta(days=2))


async def morning_text(session: AsyncSession, user: User, now: datetime) -> str | None:
    today, tomorrow, _ = _day_bounds(now, user.timezone)
    tasks = await repo.list_active_tasks_between(session, user.id, today, tomorrow)
    if not tasks:
        return None

    greeting = "☀️ <b>Xayrli tong!</b>" if to_local(now, user.timezone).hour < 12 else "📅 <b>Salom!</b>"
    lines = [f"{greeting} Bugun {len(tasks)} ta ishingiz bor:\n", *_task_lines(_with_due(tasks), user.timezone)]
    if overdue := await repo.count_overdue(session, user.id, today):
        lines.append(f"\n⚠️ Oldingi kunlardan bajarilmagan: {overdue} ta")
    return "\n".join(lines)


async def evening_text(session: AsyncSession, user: User, now: datetime) -> str | None:
    tz = user.timezone
    today, tomorrow, after = _day_bounds(now, tz)
    done = await repo.count_done(session, user.id, today, tomorrow)
    todays = await repo.list_active_tasks_between(session, user.id, today, tomorrow)
    missed = [t for t in todays if t.due_at <= now]
    later = [t for t in todays if t.due_at > now]

    plans = _with_due(await repo.list_active_tasks_between(session, user.id, tomorrow, after))
    for task in later:  # bugun hali bo'ladigan har kungi ish ertaga ham bor
        if task.recurrence:
            due = next_due_utc(task.recurrence, task.due_at, tz, task.due_at)
            if due < after:
                plans.append((due, task))
    plans.sort(key=lambda item: item[0])

    if not (done or todays or plans):
        return None

    lines = ["🌙 <b>Xayrli kech!</b>" if to_local(now, tz).hour >= 16 else "📅 <b>Salom!</b>"]
    if done:
        lines.append(f"\n✅ Bugun <b>{done} ta</b> ish bajardingiz. Barakalla! 👏")
    if missed:
        lines += [f"\n⚠️ <b>Bajarilmay qoldi</b> ({len(missed)} ta):", *_task_lines(_with_due(missed), tz)]
    if later:
        lines += [f"\n⏳ <b>Bugun yana bor</b> ({len(later)} ta):", *_task_lines(_with_due(later), tz)]
    if plans:
        lines += [f"\n📅 <b>Ertaga</b> ({len(plans)} ta):", *_task_lines(plans, tz)]
    else:
        lines.append("\n📅 Ertaga rejalashtirilgan ish yo'q.")
    return "\n".join(lines)


TEXTS = {"morning": morning_text, "evening": evening_text}


async def send_digests(bot: Bot, sessionmaker: async_sessionmaker, now: datetime | None = None) -> None:
    now = now or utcnow()
    async with sessionmaker() as session:
        for tz in await repo.get_timezones(session):
            local = to_local(now, tz)
            for kind, make_text in TEXTS.items():
                for user in await repo.get_digest_users(session, kind, tz, local, WINDOW):
                    # Yuborishdan oldin belgilanadi: bir kunda ikki marta ketmaydi
                    await repo.set_digest_date(session, user, kind, local.date().isoformat())
                    text = await make_text(session, user, now)
                    if text is None:
                        continue
                    try:
                        await bot.send_message(user.id, text, reply_markup=digest_kb(kind))
                    except TelegramForbiddenError:
                        logger.info("Foydalanuvchi %s botni bloklagan", user.id)
                    except (TelegramRetryAfter, TelegramNetworkError, TelegramServerError) as e:
                        logger.warning("Xulosa hozir ketmadi, qayta urinamiz: %s", e)
                        await repo.set_digest_date(session, user, kind, "")
                        if isinstance(e, TelegramRetryAfter):
                            await asyncio.sleep(e.retry_after)
                        return
                    except Exception:
                        logger.exception("Xulosa yuborilmadi")
                    await asyncio.sleep(0.05)  # Telegram limitlaridan oshmaslik uchun


async def digest_loop(bot: Bot, sessionmaker: async_sessionmaker) -> None:
    logger.info("Ertalabki va kechki xulosa yoqildi")
    while True:
        try:
            await send_digests(bot, sessionmaker)
        except Exception:
            logger.exception("Xulosada xato")
        await asyncio.sleep(CHECK_INTERVAL)
