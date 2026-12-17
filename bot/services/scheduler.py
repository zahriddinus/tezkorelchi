"""Fon jarayoni: vaqti kelgan eslatmalarni topib yuboradi.

Eslatmalar bazada saqlanadi, shuning uchun bot qayta ishga tushsa ham hech narsa yo'qolmaydi.

Qat'iy rejim: "aynan vaqtida" va "keyinroq" eslatmalariga foydalanuvchi javob bermasa,
ular har `nag_interval` daqiqada `nag_count` martagacha takrorlanadi.
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta

from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from aiogram.types import BufferedInputFile, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.db import repo
from bot.db.models import Reminder
from bot.i18n import set_lang
from bot.keyboards.inline import reminder_kb
from bot.services.tts import speak_task
from bot.utils.formatting import reminder_message_text
from bot.utils.timeutils import utcnow

logger = logging.getLogger(__name__)

CHECK_INTERVAL = 10  # soniya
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


async def _remove_old_buttons(bot: Bot, chat_id: int, message_id: int) -> None:
    try:
        await bot.edit_message_reply_markup(chat_id=chat_id, message_id=message_id, reply_markup=None)
    except TelegramBadRequest:
        pass  # xabar o'chirilgan yoki tugmalari allaqachon olingan
    except Exception:
        logger.warning("Eski xabar tugmalarini olib bo'lmadi", exc_info=True)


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

            if repeat_id is not None:
                await repo.set_prev_message(session, repeat_id, message.message_id)
            if reminder.prev_message_id:
                await _remove_old_buttons(bot, task.user_id, reminder.prev_message_id)

            await asyncio.sleep(0.05)  # Telegram limitlaridan oshmaslik uchun


async def roll_over_tasks(sessionmaker: async_sessionmaker) -> None:
    """Javobsiz qolgan takrorlanuvchi ishlarni navbatdagi vaqtga o'tkazadi."""
    async with sessionmaker() as session:
        for task in await repo.get_finished_recurring(session, utcnow()):
            await repo.advance_task(session, task, done=False)


async def reminder_loop(bot: Bot, sessionmaker: async_sessionmaker) -> None:
    global last_success
    logger.info("Eslatmalar jarayoni ishga tushdi")
    while True:
        try:
            await send_due_reminders(bot, sessionmaker)
            await roll_over_tasks(sessionmaker)
            last_success = time.monotonic()
        except Exception:
            logger.exception("Eslatmalarni tekshirishda xato")
        await asyncio.sleep(CHECK_INTERVAL)
