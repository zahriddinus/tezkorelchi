"""Fon jarayoni: vaqti kelgan eslatmalarni topib yuboradi.

Eslatmalar bazada saqlanadi, shuning uchun bot qayta ishga tushsa ham hech narsa yo'qolmaydi.
"""

import asyncio
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.db import repo
from bot.keyboards.inline import reminder_kb
from bot.utils.formatting import reminder_message_text
from bot.utils.timeutils import utcnow

logger = logging.getLogger(__name__)

CHECK_INTERVAL = 30  # soniya


async def send_due_reminders(bot: Bot, sessionmaker: async_sessionmaker) -> None:
    async with sessionmaker() as session:
        now = utcnow()
        reminders = await repo.get_due_reminders(session, now)

        # Bitta ishning bir nechta eslatmasi birdan to'planib qolsa (bot o'chiq turgan bo'lsa),
        # faqat eng oxirgisini yuboramiz
        latest = {r.task_id: r.id for r in reminders}  # remind_at bo'yicha tartiblangan

        for reminder in reminders:
            task = reminder.task
            reminder.sent = True

            if latest[task.id] != reminder.id:
                continue
            # Ish vaqti o'tgandan keyin "1 soat qoldi" deb yubormaymiz
            if reminder.offset_minutes and task.due_at <= now:
                continue

            try:
                await bot.send_message(
                    task.user_id,
                    reminder_message_text(reminder, task.user.timezone),
                    reply_markup=reminder_kb(task.id),
                )
            except TelegramForbiddenError:
                logger.info("Foydalanuvchi %s botni bloklagan", task.user_id)
            except TelegramRetryAfter as e:
                reminder.sent = False  # keyingi aylanishda qayta urinamiz
                logger.warning("Telegram limiti: %s soniya kutamiz", e.retry_after)
                await asyncio.sleep(e.retry_after)
                break
            except Exception:
                logger.exception("Eslatma #%s yuborilmadi", reminder.id)

            await asyncio.sleep(0.05)  # Telegram limitlaridan oshmaslik uchun

        await session.commit()


async def reminder_loop(bot: Bot, sessionmaker: async_sessionmaker) -> None:
    logger.info("Eslatmalar jarayoni ishga tushdi")
    while True:
        try:
            await send_due_reminders(bot, sessionmaker)
        except Exception:
            logger.exception("Eslatmalarni tekshirishda xato")
        await asyncio.sleep(CHECK_INTERVAL)
