"""Baza bilan ishlaydigan barcha so'rovlar shu yerda."""

from datetime import datetime, timedelta

from aiogram.types import User as TgUser
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Reminder, Task, TaskStatus, User
from bot.utils.timeutils import utcnow


# ---------- Foydalanuvchilar ----------

async def get_or_create_user(session: AsyncSession, tg_user: TgUser, default_tz: str) -> User:
    user = await session.get(User, tg_user.id)
    if user is None:
        user = User(id=tg_user.id, full_name=tg_user.full_name, timezone=default_tz)
        session.add(user)
        await session.commit()
    elif user.full_name != tg_user.full_name:
        user.full_name = tg_user.full_name
        await session.commit()
    return user


async def set_timezone(session: AsyncSession, user: User, tz: str) -> None:
    user.timezone = tz
    await session.commit()


# ---------- Ishlar ----------

async def create_task(
    session: AsyncSession, user_id: int, title: str, due_at: datetime, offsets: list[int]
) -> Task:
    task = Task(user_id=user_id, title=title, due_at=due_at, status=TaskStatus.ACTIVE)
    task.reminders = [
        Reminder(offset_minutes=m, remind_at=due_at - timedelta(minutes=m), sent=False)
        for m in sorted(set(offsets), reverse=True)
    ]
    session.add(task)
    await session.commit()
    return task


async def update_task(
    session: AsyncSession,
    task: Task,
    *,
    title: str | None = None,
    due_at: datetime | None = None,
    offsets: list[int] | None = None,
) -> Task:
    """Faqat berilgan maydonlarni o'zgartiradi. offsets berilsa, eslatmalar qaytadan tuziladi."""
    if title is not None:
        task.title = title
    if due_at is not None:
        task.due_at = due_at
    if offsets is not None:
        task.reminders = [
            Reminder(offset_minutes=m, remind_at=task.due_at - timedelta(minutes=m), sent=False)
            for m in sorted(set(offsets), reverse=True)
        ]
    await session.commit()
    return task


async def get_task(session: AsyncSession, user_id: int, task_id: int) -> Task | None:
    result = await session.execute(
        select(Task).where(Task.id == task_id, Task.user_id == user_id)
    )
    return result.unique().scalar_one_or_none()


async def count_active_tasks(session: AsyncSession, user_id: int) -> int:
    result = await session.execute(
        select(func.count(Task.id)).where(
            Task.user_id == user_id, Task.status == TaskStatus.ACTIVE
        )
    )
    return result.scalar_one()


async def list_active_tasks(
    session: AsyncSession, user_id: int, limit: int, offset: int = 0
) -> list[Task]:
    result = await session.execute(
        select(Task)
        .where(Task.user_id == user_id, Task.status == TaskStatus.ACTIVE)
        .order_by(Task.due_at)
        .limit(limit)
        .offset(offset)
    )
    return list(result.unique().scalars())


async def list_active_tasks_between(
    session: AsyncSession, user_id: int, start: datetime, end: datetime
) -> list[Task]:
    result = await session.execute(
        select(Task)
        .where(
            Task.user_id == user_id,
            Task.status == TaskStatus.ACTIVE,
            Task.due_at >= start,
            Task.due_at < end,
        )
        .order_by(Task.due_at)
    )
    return list(result.unique().scalars())


async def mark_done(session: AsyncSession, task: Task) -> None:
    task.status = TaskStatus.DONE
    # Yuborilmagan eslatmalarni o'chiramiz (delete-orphan ularni bazadan ham o'chiradi)
    task.reminders = [r for r in task.reminders if r.sent]
    await session.commit()


async def delete_task(session: AsyncSession, task: Task) -> None:
    await session.delete(task)
    await session.commit()


async def snooze(session: AsyncSession, task: Task, minutes: int) -> None:
    task.reminders.append(
        Reminder(
            offset_minutes=None,
            remind_at=utcnow() + timedelta(minutes=minutes),
            sent=False,
        )
    )
    await session.commit()


# ---------- Statistika (admin uchun) ----------

async def get_stats(session: AsyncSession, day_start: datetime, week_start: datetime) -> dict[str, int]:
    """day_start / week_start: UTC (naive). Barcha sonlar bitta lug'atda qaytadi."""
    now = utcnow()

    async def count(stmt) -> int:
        return (await session.execute(stmt)).scalar_one()

    return {
        "users_total": await count(select(func.count(User.id))),
        "users_today": await count(select(func.count(User.id)).where(User.created_at >= day_start)),
        "users_week": await count(select(func.count(User.id)).where(User.created_at >= week_start)),
        "users_with_tasks": await count(
            select(func.count(func.distinct(Task.user_id))).where(Task.status == TaskStatus.ACTIVE)
        ),
        "tasks_active": await count(select(func.count(Task.id)).where(Task.status == TaskStatus.ACTIVE)),
        "tasks_overdue": await count(
            select(func.count(Task.id)).where(Task.status == TaskStatus.ACTIVE, Task.due_at <= now)
        ),
        "tasks_done": await count(select(func.count(Task.id)).where(Task.status == TaskStatus.DONE)),
        "tasks_today": await count(select(func.count(Task.id)).where(Task.created_at >= day_start)),
        "tasks_week": await count(select(func.count(Task.id)).where(Task.created_at >= week_start)),
        "reminders_sent_today": await count(
            select(func.count(Reminder.id)).where(
                Reminder.sent.is_(True), Reminder.remind_at >= day_start, Reminder.remind_at <= now
            )
        ),
        "reminders_pending": await count(select(func.count(Reminder.id)).where(Reminder.sent.is_(False))),
    }


# ---------- Eslatmalar (scheduler uchun) ----------

async def get_due_reminders(session: AsyncSession, now: datetime, limit: int = 100) -> list[Reminder]:
    result = await session.execute(
        select(Reminder)
        .join(Reminder.task)
        .where(
            Reminder.sent.is_(False),
            Reminder.remind_at <= now,
            Task.status == TaskStatus.ACTIVE,
        )
        .order_by(Reminder.remind_at)
        .limit(limit)
    )
    return list(result.unique().scalars())
