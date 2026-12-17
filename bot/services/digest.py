"""Ertalabki xulosa (kecha qolgan va bugungi ishlar) va kechki xulosa (kun natijasi, ertangi ishlar).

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
from bot.i18n import set_lang, t
from bot.keyboards.inline import digest_kb
from bot.utils.recurrence import next_due_utc
from bot.utils.timeutils import to_local, to_utc, utcnow

logger = logging.getLogger(__name__)

CHECK_INTERVAL = 30  # soniya
WINDOW = 60  # daqiqa: bot o'chiq turgan bo'lsa, shuncha kechikib ham yuboriladi
MAX_LINES = 10  # har bir ro'yxatda
MAX_TITLE = 60


def _task_lines(items: list[tuple[datetime, str]], tz: str) -> list[str]:
    lines = []
    for due, full_title in items[:MAX_LINES]:
        title = full_title if len(full_title) <= MAX_TITLE else full_title[:MAX_TITLE - 1] + "…"
        lines.append(f"🕑 <b>{to_local(due, tz):%H:%M}</b> — {escape(title)}")
    if len(items) > MAX_LINES:
        lines.append(t("and_more", n=len(items) - MAX_LINES))
    return lines


def _with_due(tasks: list[Task]) -> list[tuple[datetime, str]]:
    return [(task.due_at, task.title) for task in tasks]


def _day_bounds(now: datetime, tz: str) -> tuple[datetime, datetime, datetime]:
    """Bugun, ertaga va indin boshlanadigan vaqtlar (UTC)."""
    start = to_local(now, tz).replace(hour=0, minute=0, second=0, microsecond=0)
    return to_utc(start), to_utc(start + timedelta(days=1)), to_utc(start + timedelta(days=2))


async def morning_text(session: AsyncSession, user: User, now: datetime) -> str | None:
    tz = user.timezone
    today, tomorrow, _ = _day_bounds(now, tz)
    yesterday = to_utc(to_local(today, tz) - timedelta(days=1))

    tasks = await repo.list_active_tasks_between(session, user.id, today, tomorrow)
    results = await repo.list_day_results(session, user.id, yesterday, today)
    missed = sorted(
        [(due, title) for due, title, ok in results if not ok]
        + _with_due(await repo.list_active_tasks_between(session, user.id, yesterday, today))
    )
    if not (tasks or missed):
        return None

    lines = [t("good_morning") if to_local(now, tz).hour < 12 else t("hello")]
    if missed:
        lines += ["\n" + t("missed_yesterday", n=len(missed)), *_task_lines(missed, tz)]
    if tasks:
        lines += ["\n" + t("todo_today", n=len(tasks)), *_task_lines(_with_due(tasks), tz)]
    else:
        lines.append("\n" + t("nothing_today"))
    if overdue := await repo.count_overdue(session, user.id, yesterday):
        lines.append("\n" + t("older_overdue", n=overdue))
    return "\n".join(lines)


def _progress(done: int, total: int) -> str:
    filled = done * 10 // total
    return "🟩" * filled + "⬜" * (10 - filled) + f" {done * 100 // total}%"


async def evening_text(session: AsyncSession, user: User, now: datetime) -> str | None:
    tz = user.timezone
    today, tomorrow, after = _day_bounds(now, tz)
    results = await repo.list_day_results(session, user.id, today, tomorrow)
    active = await repo.list_active_tasks_between(session, user.id, today, tomorrow)
    extra = await repo.count_done_other_days(session, user.id, today, tomorrow)

    later = [task for task in active if task.due_at > now]
    done = sorted((due, title) for due, title, ok in results if ok)
    missed = sorted(
        [(due, title) for due, title, ok in results if not ok]
        + _with_due([task for task in active if task.due_at <= now])
    )

    plans = _with_due(await repo.list_active_tasks_between(session, user.id, tomorrow, after))
    for task in later:  # bugun hali bo'ladigan har kungi ish ertaga ham bor
        if task.recurrence:
            due = next_due_utc(task.recurrence, task.due_at, tz, task.due_at)
            if due < after:
                plans.append((due, task.title))
    plans.sort()

    total = len(done) + len(missed) + len(later)
    if not (total or extra or plans):
        return None

    lines = [t("good_evening") if to_local(now, tz).hour >= 16 else t("hello")]
    if total:
        lines += [
            f"\n{t('day_result')}\n{_progress(len(done), total)}\n",
            t("count_planned", n=total),
            t("count_done", n=len(done)),
            t("count_missed", n=len(missed)),
        ]
        if later:
            lines.append(t("count_later", n=len(later)))
        if len(done) == total:
            lines.append("\n" + t("all_done"))
    else:
        lines.append("\n" + t("nothing_was_planned"))
    if extra:
        lines.append("\n" + t("done_other_days", n=extra))

    if done:
        lines += ["\n" + t("list_done"), *_task_lines(done, tz)]
    if missed:
        lines += ["\n" + t("list_missed"), *_task_lines(missed, tz)]
    if later:
        lines += ["\n" + t("list_later"), *_task_lines(_with_due(later), tz)]
    if plans:
        lines += ["\n" + t("list_tomorrow", n=len(plans)), *_task_lines(plans, tz)]
    else:
        lines.append("\n" + t("nothing_tomorrow"))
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
                    set_lang(user.language)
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
