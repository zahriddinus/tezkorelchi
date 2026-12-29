"""Baza bilan ishlaydigan barcha so'rovlar shu yerda."""

import logging
import secrets
from datetime import datetime, timedelta

from aiogram.types import User as TgUser
from sqlalchemy import ColumnElement, delete, func, insert, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import raiseload

from bot.db.models import Counter, Occurrence, Reminder, Task, TaskStatus, User
from bot.i18n import detect_lang
from bot.utils.recurrence import next_due_utc
from bot.utils.timeutils import local_now, utcnow

logger = logging.getLogger(__name__)


# ---------- Foydalanuvchilar ----------

# Xulosa turi -> User ustunlarining boshi
DIGEST_PREFIX = {"morning": "digest", "evening": "evening"}
DEFAULT_DIGEST = {"morning": (7, 0), "evening": (21, 0)}


def _apply_digest_time(user: User, kind: str, hour: int, minute: int) -> None:
    prefix = DIGEST_PREFIX[kind]
    now = local_now(user.timezone)
    # Vaqt bugun hali kelmagan bo'lsa shu bugun, o'tib bo'lgan bo'lsa ertadan yuboriladi
    passed = (now.hour, now.minute) >= (hour, minute)
    setattr(user, f"{prefix}_hour", hour)
    setattr(user, f"{prefix}_minute", minute)
    setattr(user, f"{prefix}_date", now.date().isoformat() if passed else "")


def digest_time(user: User, kind: str) -> tuple[int, int]:
    prefix = DIGEST_PREFIX[kind]
    return getattr(user, f"{prefix}_hour"), getattr(user, f"{prefix}_minute")


async def get_or_create_user(session: AsyncSession, tg_user: TgUser, default_tz: str) -> User:
    user = await session.get(User, tg_user.id)
    if user is None:
        user = User(
            id=tg_user.id, full_name=tg_user.full_name, username=tg_user.username,
            timezone=default_tz, language=detect_lang(tg_user.language_code),
        )
        _apply_digest_time(user, "morning", *DEFAULT_DIGEST["morning"])
        _apply_digest_time(user, "evening", *DEFAULT_DIGEST["evening"])
        session.add(user)
        try:
            await session.commit()
        except IntegrityError:  # yangi odam tugmani ikki marta tez bosgan: boshqa so'rov yaratib ulgurgan
            await session.rollback()
            user = await session.get_one(User, tg_user.id)
    elif (user.full_name, user.username) != (tg_user.full_name, tg_user.username):
        user.full_name, user.username = tg_user.full_name, tg_user.username
        await session.commit()
    return user


async def migrate_group(session: AsyncSession, old_id: int, new_id: int) -> bool:
    """Oddiy guruh superguruhga aylandi: Telegram unga yangi ID beradi, sozlama va ishlarni shunga ko'chiramiz.

    Telegram bu haqda ikki marta xabar beradi (eski va yangi guruhdan). Ikkinchisida ko'chiradigan narsa
    qolmagan bo'ladi va False qaytadi.
    """
    old = (await session.execute(select(User.__table__).where(User.id == old_id))).mappings().one_or_none()
    if old is None:
        return False
    settings = {name: value for name, value in old.items() if name != "id"}
    quiet = {"synchronize_session": False}
    # Yangi guruhdan birinchi xabar oldinroq kelgan bo'lsa, uning qatori bor: eski sozlamalar o'shanga yoziladi
    updated = await session.execute(update(User).where(User.id == new_id).values(settings).execution_options(**quiet))
    if updated.rowcount == 0:
        await session.execute(insert(User).values(id=new_id, **settings))
    # Eski xabar ID lari yangi guruhda boshqa xabarlarga to'g'ri keladi, shuning uchun tozalanadi
    await session.execute(
        update(Task).where(Task.user_id == old_id)
        .values(user_id=new_id, reminder_message_id=None).execution_options(**quiet)
    )
    await session.execute(
        update(Occurrence).where(Occurrence.user_id == old_id).values(user_id=new_id).execution_options(**quiet)
    )
    await session.execute(delete(User).where(User.id == old_id).execution_options(**quiet))
    await session.commit()
    logger.info("Guruh superguruhga aylandi: %s -> %s", old_id, new_id)
    return True


async def set_language(session: AsyncSession, user: User, language: str) -> None:
    user.language = language
    await session.commit()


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


async def set_digest_time(
    session: AsyncSession, user: User, kind: str, hour: int, minute: int = 0
) -> None:
    _apply_digest_time(user, kind, hour, minute)
    await session.commit()


async def set_digest_date(session: AsyncSession, user: User, kind: str, day: str) -> None:
    setattr(user, f"{DIGEST_PREFIX[kind]}_date", day)
    await session.commit()


async def get_timezones(session: AsyncSession) -> list[str]:
    return list((await session.execute(select(User.timezone).distinct())).scalars())


async def get_digest_users(
    session: AsyncSession, kind: str, tz: str, local: datetime, window: int
) -> list[User]:
    """Xulosa vaqti oxirgi `window` daqiqa ichida kelgan va bugun hali olmaganlar."""
    hour, minute, sent_date = (
        getattr(User, f"{DIGEST_PREFIX[kind]}_{part}") for part in ("hour", "minute", "date")
    )
    now = local.hour * 60 + local.minute
    chosen = hour * 60 + minute
    result = await session.execute(
        select(User).where(
            User.timezone == tz,
            hour >= 0,
            chosen > now - window,
            chosen <= now,
            sent_date != local.date().isoformat(),
        )
    )
    return list(result.scalars())


async def set_voice(session: AsyncSession, user: User, voice: str) -> None:
    user.voice = voice
    await session.commit()


async def set_sound_tips_left(session: AsyncSession, user: User, count: int) -> None:
    user.sound_tips_left = count
    await session.commit()


# ---------- Ishlar ----------

def _build_reminders(due_at: datetime, offsets: list[int], recurrence: str) -> list[Reminder]:
    """Takrorlanuvchi ishda o'tib ketgan eslatmalar tashlab ketiladi: ular keyingi safar ishlaydi."""
    now = utcnow()
    return [
        Reminder(offset_minutes=m, remind_at=due_at - timedelta(minutes=m), sent=False)
        for m in sorted(set(offsets), reverse=True)
        if not recurrence or due_at - timedelta(minutes=m) > now
    ]


def _pack_offsets(offsets: list[int]) -> str:
    return ",".join(str(m) for m in sorted(set(offsets)))


def task_offsets(task: Task) -> list[int]:
    return [int(m) for m in task.offsets.split(",") if m]


async def create_task(
    session: AsyncSession,
    user_id: int,
    title: str,
    due_at: datetime,
    offsets: list[int],
    nag: bool = True,
    recurrence: str = "",
    assignee: dict | None = None,
    creator_id: int | None = None,
) -> Task:
    """assignee: {"id", "username", "name"} (guruhda ish topshirilganda)."""
    assignee = assignee or {}
    task = Task(
        user_id=user_id, title=title, due_at=due_at, status=TaskStatus.ACTIVE, nag=nag,
        recurrence=recurrence, offsets=_pack_offsets(offsets),
        assignee_id=assignee.get("id"), assignee_username=assignee.get("username"),
        assignee_name=assignee.get("name"), creator_id=creator_id,
    )
    task.reminders = _build_reminders(due_at, offsets, recurrence)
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
    recurrence: str | None = None,
) -> Task:
    """Faqat berilgan maydonlarni o'zgartiradi. offsets berilsa, eslatmalar qaytadan tuziladi."""
    if title is not None:
        task.title = title
    if due_at is not None:
        task.due_at = due_at
    if nag is not None:
        task.nag = nag
    if recurrence is not None:
        task.recurrence = recurrence
    if offsets is not None:
        task.offsets = _pack_offsets(offsets)
        task.reminders = _build_reminders(task.due_at, offsets, task.recurrence)
    await session.commit()
    return task


async def ensure_share_token(session: AsyncSession, task: Task) -> str:
    if not task.share_token:
        task.share_token = secrets.token_urlsafe(9)
        await session.commit()
    return task.share_token


async def get_task_by_token(session: AsyncSession, token: str) -> Task | None:
    result = await session.execute(
        select(Task).where(Task.share_token == token, Task.status == TaskStatus.ACTIVE)
    )
    return result.unique().scalars().first()


async def has_same_task(session: AsyncSession, user_id: int, title: str, due_at: datetime) -> bool:
    result = await session.execute(
        select(func.count(Task.id)).where(
            Task.user_id == user_id, Task.title == title, Task.due_at == due_at, Task.status == TaskStatus.ACTIVE
        )
    )
    return result.scalar_one() > 0


async def find_user_by_username(session: AsyncSession, username: str) -> User | None:
    result = await session.execute(
        select(User).where(User.id > 0, func.lower(User.username) == username.lower())
    )
    return result.scalars().first()


async def set_assignee_id(session: AsyncSession, task: Task, user_id: int) -> None:
    task.assignee_id = user_id
    await session.commit()


async def bump_counter(session: AsyncSession, name: str, day: str) -> int:
    """Hisoblagichni bittaga oshiradi va yangi qiymatni qaytaradi."""
    counter = await session.get(Counter, (name, day))
    if counter is None:
        counter = Counter(name=name, day=day, value=0)
        session.add(counter)
    counter.value += 1
    await session.commit()
    return counter.value


async def get_counter(session: AsyncSession, name: str, day: str) -> int:
    counter = await session.get(Counter, (name, day))
    return counter.value if counter else 0


async def drop_old_counters(session: AsyncSession, prefix: str, before_day: str) -> None:
    await session.execute(
        delete(Counter).where(Counter.name.startswith(prefix, autoescape=True), Counter.day < before_day)
        .execution_options(synchronize_session=False)
    )
    await session.commit()


async def get_task(session: AsyncSession, user_id: int, task_id: int) -> Task | None:
    result = await session.execute(
        select(Task).where(Task.id == task_id, Task.user_id == user_id, Task.status != TaskStatus.DELETED)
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
        .options(raiseload(Task.reminders))  # ro'yxatda eslatmalar kerak emas: yuklanmaydi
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
        .options(raiseload(Task.reminders))
        .where(
            Task.user_id == user_id,
            Task.status == TaskStatus.ACTIVE,
            Task.due_at >= start,
            Task.due_at < end,
        )
        .order_by(Task.due_at)
    )
    return list(result.unique().scalars())


async def advance_task(session: AsyncSession, task: Task, *, done: bool) -> bool:
    """Takrorlanuvchi ishni navbatdagi vaqtga o'tkazadi. Shu orada boshqa joyda o'tkazilgan bo'lsa False."""
    now = utcnow()
    next_due = next_due_utc(task.recurrence, task.due_at, task.user.timezone, now)
    result = await session.execute(
        update(Task)
        .where(Task.id == task.id, Task.due_at == task.due_at, Task.status == TaskStatus.ACTIVE)
        # Xabar ID si tozalanadi: o'tgan safar xabari chatda qoladi ("Bajarildi"ni kech bossa ham bo'ladi)
        .values(due_at=next_due, reminder_message_id=None)
        .execution_options(synchronize_session=False)
    )
    moved = result.rowcount > 0
    if moved:
        session.add(Occurrence(
            task_id=task.id, user_id=task.user_id, title=task.title,
            due_at=task.due_at, done_at=now if done else None,
        ))
        await session.execute(
            delete(Occurrence)
            .where(Occurrence.task_id == task.id, Occurrence.due_at < now - timedelta(days=40))
            .execution_options(synchronize_session=False)
        )
        # Yuborilganlari statistika uchun 2 kun saqlanadi
        await session.execute(
            delete(Reminder)
            .where(
                Reminder.task_id == task.id,
                Reminder.sent.is_(False) | (Reminder.remind_at < now - timedelta(days=2)),
            )
            .execution_options(synchronize_session=False)
        )
        for r in _build_reminders(next_due, task_offsets(task), task.recurrence):
            await session.execute(
                insert(Reminder).values(
                    task_id=task.id, offset_minutes=r.offset_minutes, remind_at=r.remind_at,
                    sent=False, attempt=0,
                )
            )
    await session.commit()
    await session.refresh(task, ["due_at", "reminders"])
    return moved


async def get_finished_recurring(session: AsyncSession, now: datetime, limit: int = 100) -> list[Task]:
    """Vaqti o'tgan va kutilayotgan eslatmasi (takror, "keyinroq") qolmagan takrorlanuvchi ishlar."""
    waiting = select(Reminder.id).where(Reminder.task_id == Task.id, Reminder.sent.is_(False)).exists()
    result = await session.execute(
        select(Task)
        .where(Task.status == TaskStatus.ACTIVE, Task.recurrence != "", Task.due_at <= now, ~waiting)
        .limit(limit)
    )
    return list(result.unique().scalars())


async def drop_snoozed(session: AsyncSession, task: Task) -> None:
    await session.execute(
        delete(Reminder).where(
            Reminder.task_id == task.id, Reminder.sent.is_(False), Reminder.offset_minutes.is_(None)
        )
    )
    await session.commit()
    await session.refresh(task, ["reminders"])


async def count_overdue(session: AsyncSession, user_id: int, before: datetime) -> int:
    result = await session.execute(
        select(func.count(Task.id)).where(
            Task.user_id == user_id, Task.status == TaskStatus.ACTIVE, Task.due_at < before
        )
    )
    return result.scalar_one()


def _not_deleted(model: type[Task] | type[Occurrence]) -> ColumnElement[bool]:
    if model is Task:
        return Task.status != TaskStatus.DELETED
    return Occurrence.task_id.not_in(select(Task.id).where(Task.status == TaskStatus.DELETED))


async def list_day_results(
    session: AsyncSession, user_id: int, start: datetime, end: datetime
) -> list[tuple[datetime, str, bool]]:
    """Shu kunga rejalangan va natijasi ma'lum ishlar: (vaqti, nomi, bajarildimi)."""
    finished = await session.execute(
        select(Task.due_at, Task.title).where(
            Task.user_id == user_id, Task.status == TaskStatus.DONE, Task.due_at >= start, Task.due_at < end
        )
    )
    past = await session.execute(
        select(Occurrence.due_at, Occurrence.title, Occurrence.done_at).where(
            Occurrence.user_id == user_id, Occurrence.due_at >= start, Occurrence.due_at < end, _not_deleted(Occurrence)
        )
    )
    return [(due, title, True) for due, title in finished] + [
        (due, title, done_at is not None) for due, title, done_at in past
    ]


async def count_done_other_days(session: AsyncSession, user_id: int, start: datetime, end: datetime) -> int:
    """Shu kuni bajarilgan, lekin boshqa kunga rejalangan ishlar soni."""
    total = 0
    for model in (Task, Occurrence):
        result = await session.execute(
            select(func.count(model.id)).where(
                model.user_id == user_id,
                model.done_at >= start,
                model.done_at < end,
                or_(model.due_at < start, model.due_at >= end),
                _not_deleted(model),
            )
        )
        total += result.scalar_one()
    return total


async def mark_occurrence_done(session: AsyncSession, task: Task, due_at: datetime | None) -> None:
    """Kechikib bosilgan "Bajarildi": o'tib ketgan safar bajarilgan deb belgilanadi (None = eng oxirgisi)."""
    query = select(Occurrence).where(Occurrence.task_id == task.id)
    if due_at is not None:
        query = query.where(Occurrence.due_at == due_at)
    occurrence = (await session.execute(query.order_by(Occurrence.due_at.desc()).limit(1))).scalar_one_or_none()
    if occurrence is not None and occurrence.done_at is None:
        occurrence.done_at = utcnow()
        await session.commit()


async def mark_done(session: AsyncSession, task: Task) -> None:
    task.status = TaskStatus.DONE
    task.done_at = utcnow()
    # To'g'ridan-to'g'ri DELETE: scheduler shu orada qo'shgan takror ham o'chadi
    await session.execute(
        delete(Reminder).where(Reminder.task_id == task.id, Reminder.sent.is_(False))
    )
    await session.commit()
    await session.refresh(task, ["reminders"])


async def delete_task(session: AsyncSession, task: Task) -> None:
    """Ishni yashiradi. restore_task() bilan qaytarsa bo'ladi, keyin purge_deleted() butunlay o'chiradi."""
    task.status = TaskStatus.DELETED
    task.deleted_at = utcnow()
    await session.commit()


async def restore_task(session: AsyncSession, user_id: int, task_id: int) -> Task | None:
    result = await session.execute(
        select(Task).where(Task.id == task_id, Task.user_id == user_id, Task.status == TaskStatus.DELETED)
    )
    task = result.unique().scalar_one_or_none()
    if task is not None:
        task.status = TaskStatus.DONE if task.done_at else TaskStatus.ACTIVE
        task.deleted_at = None
        await session.commit()
    return task


async def purge_deleted(session: AsyncSession, before: datetime) -> None:
    """Qaytarish muddati o'tgan ishlarni bazadan butunlay o'chiradi."""
    expired = select(Task.id).where(Task.status == TaskStatus.DELETED, Task.deleted_at < before)
    for model in (Reminder, Occurrence):
        await session.execute(delete(model).where(model.task_id.in_(expired)))
    await session.execute(delete(Task).where(Task.status == TaskStatus.DELETED, Task.deleted_at < before))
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


async def snooze(session: AsyncSession, task: Task, remind_at: datetime) -> None:
    """Yana bir marta eslatadi (remind_at: UTC, naive)."""
    await stop_repeats(session, task)
    task.reminders.append(Reminder(offset_minutes=None, remind_at=remind_at, sent=False))
    await session.commit()


async def get_task_by_reminder_message(session: AsyncSession, user_id: int, message_id: int) -> Task | None:
    """Eslatma xabariga javob yozilganda: o'sha xabar qaysi faol ishniki."""
    result = await session.execute(
        select(Task).where(
            Task.user_id == user_id, Task.reminder_message_id == message_id, Task.status == TaskStatus.ACTIVE
        )
    )
    return result.unique().scalars().first()


# ---------- Statistika (admin uchun) ----------

async def get_stats(session: AsyncSession, day_start: datetime, week_start: datetime) -> dict[str, int]:
    """day_start / week_start: UTC (naive). Barcha sonlar bitta lug'atda qaytadi."""
    now = utcnow()

    async def count(stmt) -> int:
        return (await session.execute(stmt)).scalar_one()

    return {
        "users_total": await count(select(func.count(User.id)).where(User.id > 0)),
        "users_today": await count(select(func.count(User.id)).where(User.id > 0, User.created_at >= day_start)),
        "users_week": await count(select(func.count(User.id)).where(User.id > 0, User.created_at >= week_start)),
        "groups": await count(select(func.count(User.id)).where(User.id < 0)),  # guruh chatlari manfiy ID'li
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


async def set_reminder_message(session: AsyncSession, task_id: int, message_id: int) -> None:
    await session.execute(
        update(Task)
        .where(Task.id == task_id)
        .values(reminder_message_id=message_id)
        .execution_options(synchronize_session=False)
    )
    await session.commit()
