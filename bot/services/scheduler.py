"""Fon jarayoni: vaqti kelgan eslatmalarni topib yuboradi.

Eslatmalar bazada saqlanadi, shuning uchun bot qayta ishga tushsa ham hech narsa yo'qolmaydi.

Qat'iy rejim: "aynan vaqtida" va "keyinroq" eslatmalariga foydalanuvchi javob bermasa,
ular har `nag_interval` daqiqada `nag_count` martagacha takrorlanadi.
"""

import asyncio
import contextlib
import logging
import time
from datetime import datetime, timedelta
from html import escape

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramMigrateToChat,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from aiogram.types import BufferedInputFile, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from bot.db import repo
from bot.db.models import Reminder, Task, User
from bot.i18n import set_lang, t_in
from bot.keyboards.inline import reminder_kb
from bot.services.tts import speak_task
from bot.utils.formatting import reminder_message_text
from bot.utils.timeutils import to_local, utcnow

logger = logging.getLogger(__name__)

CHECK_INTERVAL = 10  # soniya
RESTORE_PERIOD = timedelta(days=1)  # o'chirilgan ishni shuncha vaqt qaytarsa bo'ladi
TTS_PARALLEL = 5  # bir vaqtda nechta ovoz tayyorlanadi

last_success = time.monotonic()  # oxirgi muvaffaqiyatli tekshiruv (heartbeat.py uchun)


def next_repeat_at(reminder: Reminder, now: datetime) -> datetime | None:
    """Keyingi takror vaqti. Takrorlash kerak bo'lmasa None."""
    task, user = reminder.task, reminder.task.user
    if reminder.offset_minutes:  # "1 soat qoldi" kabi oldindan eslatmalar takrorlanmaydi
        return None
    if not (user.nag_enabled and task.nag) or reminder.attempt >= user.nag_count:
        return None
    return now + timedelta(minutes=user.nag_interval)


async def _send(
    bot: Bot, chat_id: int, text: str, kb: InlineKeyboardMarkup, audio: bytes | None
) -> Message:
    if audio:
        try:
            return await bot.send_voice(
                chat_id, BufferedInputFile(audio, "eslatma.mp3"), caption=text, reply_markup=kb
            )
        except TelegramBadRequest as e:  # masalan, foydalanuvchi ovozli xabarlarni taqiqlagan
            logger.warning("Ovozli eslatma ketmadi, matn yuboriladi: %s", e)
    return await bot.send_message(chat_id, text, reply_markup=kb)


async def _remove_old_message(bot: Bot, chat_id: int, message_id: int) -> None:
    """Bitta ish uchun chatda bitta eslatma turadi: eskisi o'chiriladi."""
    try:
        await bot.delete_message(chat_id, message_id)
    except TelegramBadRequest:  # 48 soatdan eski xabarni o'chirib bo'lmaydi yoki foydalanuvchi o'zi o'chirgan
        with contextlib.suppress(TelegramBadRequest):
            await bot.edit_message_reply_markup(chat_id=chat_id, message_id=message_id, reply_markup=None)
    except Exception:
        logger.warning("Eski eslatmani o'chirib bo'lmadi", exc_info=True)


async def _prepare_voices(reminders: list[Reminder]) -> dict[int, bytes | None]:
    """Ovozlarni oldindan va parallel tayyorlaydi: bir vaqtdagi eslatmalar bir-birini kutmaydi."""
    limit = asyncio.Semaphore(TTS_PARALLEL)

    async def prepare(reminder: Reminder) -> bytes | None:
        user = reminder.task.user
        async with limit:
            return await speak_task(reminder.task.title, user.voice, user.language)

    wanted = [r for r in reminders if not r.offset_minutes and r.task.user.voice]
    return dict(zip([r.id for r in wanted], await asyncio.gather(*map(prepare, wanted)), strict=True))


async def send_due_reminders(bot: Bot, sessionmaker: async_sessionmaker) -> None:
    async with sessionmaker() as session:
        now = utcnow()
        reminders = await repo.get_due_reminders(session, now)

        # Bitta ishning bir nechta eslatmasi birdan to'planib qolsa (bot o'chiq turgan bo'lsa),
        # faqat eng oxirgisini yuboramiz
        latest = {r.task_id: r.id for r in reminders}  # remind_at bo'yicha tartiblangan
        voices = await _prepare_voices([r for r in reminders if latest[r.task_id] == r.id])

        for reminder in reminders:
            task, user = reminder.task, reminder.task.user

            skip = (
                latest[task.id] != reminder.id
                # Ish vaqti o'tgandan keyin "1 soat qoldi" deb yubormaymiz
                or (reminder.offset_minutes and task.due_at <= now)
                # Foydalanuvchi qat'iy rejimni o'chirgan yoki takrorlar sonini kamaytirgan
                or (reminder.attempt > 0 and not (user.nag_enabled and task.nag))
                or reminder.attempt > user.nag_count
            )
            repeat_at = None if skip else next_repeat_at(reminder, utcnow())
            claimed, repeat_id = await repo.claim_reminder(session, reminder, repeat_at)
            if skip or not claimed:
                continue

            set_lang(user.language)
            try:
                message = await _send(
                    bot,
                    task.user_id,
                    reminder_message_text(reminder, user.timezone, is_last=repeat_at is None),
                    reminder_kb(
                        task,
                        with_ack=not reminder.offset_minutes,
                        # "Keyinroq" eslatmasi kelguncha ish keyingi safarga o'tgan bo'lsa,
                        # "Bajarildi" o'sha keyingi safarni yopib qo'ymasin
                        done_due=0 if reminder.offset_minutes is None and task.due_at > now else None,
                    ),
                    voices.get(reminder.id),
                )
            except TelegramForbiddenError:
                logger.info("Foydalanuvchi %s botni bloklagan", task.user_id)
                await repo.drop_repeat(session, repeat_id)
                continue
            except TelegramMigrateToChat as e:  # guruh ko'chgani haqidagi xabar bizga yetib kelmagan
                await repo.release_reminder(session, reminder.id, repeat_id)
                await repo.migrate_group(session, task.user_id, e.migrate_to_chat_id)
                break  # keyingi aylanishda yangi guruhga ketadi
            except TelegramRetryAfter as e:
                logger.warning("Telegram limiti: %s soniya kutamiz", e.retry_after)
                await repo.release_reminder(session, reminder.id, repeat_id)
                await asyncio.sleep(e.retry_after)
                break
            except (TelegramNetworkError, TelegramServerError) as e:
                # Vaqtinchalik uzilish: eslatma yo'qolmaydi, keyingi aylanishda qayta urinamiz
                logger.warning("Eslatma #%s hozir ketmadi, qayta urinamiz: %s", reminder.id, e)
                await repo.release_reminder(session, reminder.id, repeat_id)
                break
            except Exception:
                logger.exception("Eslatma #%s yuborilmadi", reminder.id)
                await repo.drop_repeat(session, repeat_id)
                continue

            await repo.set_reminder_message(session, task.id, message.message_id)
            if task.reminder_message_id:
                await _remove_old_message(bot, task.user_id, task.reminder_message_id)
            if task.user_id < 0 and task.assignee_id and reminder.offset_minutes == 0 and reminder.attempt == 0:
                await _notify_assignee(bot, session, task)

            await asyncio.sleep(0.05)  # Telegram limitlaridan oshmaslik uchun


async def _notify_assignee(bot: Bot, session: AsyncSession, task: Task) -> None:
    """Guruhdagi ish vaqti keldi: mas'ulga shaxsiy chatda ham aytamiz (botdan foydalansa)."""
    person = await session.get(User, task.assignee_id)
    if person is None:
        return
    text = t_in(
        person.language, "assigned_dm", group=escape(task.user.full_name), title=escape(task.title),
        when=f"{to_local(task.due_at, person.timezone):%H:%M}",
    )
    try:
        await bot.send_message(person.id, text)
    except TelegramAPIError:
        logger.info("Mas'ulga shaxsiy eslatma ketmadi: %s", person.id)


async def roll_over_tasks(sessionmaker: async_sessionmaker) -> None:
    """Javobsiz qolgan takrorlanuvchi ishlarni navbatdagi vaqtga o'tkazadi."""
    async with sessionmaker() as session:
        for task in await repo.get_finished_recurring(session, utcnow()):
            await repo.advance_task(session, task, done=False)


async def purge_deleted_tasks(sessionmaker: async_sessionmaker) -> None:
    async with sessionmaker() as session:
        await repo.purge_deleted(session, utcnow() - RESTORE_PERIOD)


async def reminder_loop(bot: Bot, sessionmaker: async_sessionmaker) -> None:
    global last_success
    logger.info("Eslatmalar jarayoni ishga tushdi")
    while True:
        try:
            await send_due_reminders(bot, sessionmaker)
            await roll_over_tasks(sessionmaker)
            await purge_deleted_tasks(sessionmaker)
            last_success = time.monotonic()
        except Exception:
            logger.exception("Eslatmalarni tekshirishda xato")
        await asyncio.sleep(CHECK_INTERVAL)
