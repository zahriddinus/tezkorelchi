"""Baza bilan ishlaydigan barcha so'rovlar shu yerda."""

from datetime import datetime, timedelta

from aiogram.types import User as TgUser
from sqlalchemy import delete, func, insert, select, update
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


async def update_nag_settings(
    session: AsyncSession,
    user: User,
    *,
    enabled: bool | None = None,
    interval: int | None = None,
    count: int | None = None,
) -> None:
    if enabled is not None:
        user.nag_enabled = enabled
    if interval is not None:
        user.nag_interval = interval
    if count is not None:
        user.nag_count = count
    await session.commit()


async def set_voice(session: AsyncSession, user: User, voice: str) -> None:
    user.voice = voice
    await session.commit()


async def set_sound_tips_left(session: AsyncSession, user: User, count: int) -> None:
    user.sound_tips_left = count
    await session.commit()


# ---------- Ishlar ----------

async def create_task(
    session: AsyncSession,
    user_id: int,
    title: str,
    due_at: datetime,
    offsets: list[int],
    nag: bool = True,
) -> Task:
    task = Task(user_id=user_id, title=title, due_at=due_at, status=TaskStatus.ACTIVE, nag=nag)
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
    nag: bool | None = None,
) -> Task:
    """Faqat berilgan maydonlarni o'zgartiradi. offsets berilsa, eslatmalar qaytadan tuziladi."""
    if title is not None:
        task.title = title
    if due_at is not None:
        task.due_at = due_at
    if nag is not None:
        task.nag = nag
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
    # To'g'ridan-to'g'ri DELETE: scheduler shu orada qo'shgan takror ham o'chadi
    await session.execute(
        delete(Reminder).where(Reminder.task_id == task.id, Reminder.sent.is_(False))
    )
    await session.commit()
    await session.refresh(task, ["reminders"])


async def delete_task(session: AsyncSession, task: Task) -> None:
    # Scheduler shu orada qo'shgan takror egasiz qolmasligi uchun eslatmalar to'g'ridan-to'g'ri o'chiriladi
    await session.execute(delete(Reminder).where(Reminder.task_id == task.id))
    await session.refresh(task, ["reminders"])
    await session.delete(task)
    await session.commit()


async def stop_repeats(session: AsyncSession, task: Task) -> None:
    """Foydalanuvchi javob berdi: qat'iy rejimning navbatdagi takrorini bekor qiladi."""
    await session.execute(
        delete(Reminder).where(
            Reminder.task_id == task.id, Reminder.sent.is_(False), Reminder.attempt > 0
        )
    )
    await session.commit()
    await session.refresh(task, ["reminders"])


async def snooze(session: AsyncSession, task: Task, minutes: int) -> None:
    await stop_repeats(session, task)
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


async def claim_reminder(
    session: AsyncSession, reminder: Reminder, repeat_at: datetime | None = None
) -> tuple[bool, int | None]:
    """Eslatmani yuborishdan OLDIN "yuborildi" deb belgilaydi va keyingi takrorni navbatga qo'yadi.

    Oldin qilinishi muhim: foydalanuvchi xabar kelishi bilan tugmani bossa,
    navbatdagi takror bazada turgan bo'ladi va bekor qilinadi.
    Qaytaradi: (eslatma hali kerakmi, takror ID si).
    """
    result = await session.execute(
        update(Reminder)
        .where(Reminder.id == reminder.id, Reminder.sent.is_(False))
        .values(sent=True)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount == 0:  # shu orada ish yopilgan yoki tahrirlangan
        await session.commit()
        return False, None

    repeat_id = None
    if repeat_at is not None:
        inserted = await session.execute(
            insert(Reminder)
            .values(
                task_id=reminder.task_id,
                offset_minutes=reminder.offset_minutes,
                remind_at=repeat_at,
                sent=False,
                attempt=reminder.attempt + 1,
            )
            .returning(Reminder.id)
        )
        repeat_id = inserted.scalar_one()
    await session.commit()
    return True, repeat_id


async def release_reminder(session: AsyncSession, reminder_id: int, repeat_id: int | None) -> None:
    """Yuborib bo'lmadi: eslatmani navbatga qaytaradi, takrorni bekor qiladi."""
    await session.execute(
        update(Reminder)
        .where(Reminder.id == reminder_id)
        .values(sent=False)
        .execution_options(synchronize_session=False)
    )
    await drop_repeat(session, repeat_id)


async def drop_repeat(session: AsyncSession, repeat_id: int | None) -> None:
    if repeat_id is not None:
        await session.execute(
            delete(Reminder)
            .where(Reminder.id == repeat_id)
            .execution_options(synchronize_session=False)
        )
    await session.commit()


async def set_prev_message(session: AsyncSession, repeat_id: int, message_id: int) -> None:
    await session.execute(
        update(Reminder)
        .where(Reminder.id == repeat_id)
        .values(prev_message_id=message_id)
        .execution_options(synchronize_session=False)
    )
    await session.commit()
