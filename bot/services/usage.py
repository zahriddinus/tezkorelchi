"""Gemini bepul limitini kuzatish: limitga yaqinlashsa yoki tugasa, adminga xabar beriladi.

Google kunlik limitni Tinch okeani vaqti bilan yarim tunda yangilaydi, shuning uchun kun shu bo'yicha hisoblanadi.
"""

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import Config
from bot.db import repo
from bot.db.models import User
from bot.utils.timeutils import local_now

logger = logging.getLogger(__name__)

GOOGLE_DAY_TZ = ZoneInfo("America/Los_Angeles")
WARN_SHARE = 0.8
VOICE_USER_PREFIX = "voice:"  # "voice:<Telegram ID>"


def google_day() -> str:
    return datetime.now(GOOGLE_DAY_TZ).date().isoformat()


async def take_voice_slot(session: AsyncSession, user: User, limit: int) -> bool:
    """Foydalanuvchining bugungi (o'z vaqti bo'yicha) ovozli xabarini sanaydi. Kunlik limiti tugagan bo'lsa False.

    Gemini'ga so'rov ketishidan OLDIN chaqiriladi: bir vaqtda yuborilgan ko'p ovoz ham limitdan oshmaydi.
    """
    today = local_now(user.timezone).date()
    count = await repo.bump_counter(session, f"{VOICE_USER_PREFIX}{user.id}", today.isoformat())
    if count == 1:  # shaxsiy hisoblagichlar yig'ilib qolmasin
        await repo.drop_old_counters(session, VOICE_USER_PREFIX, (today - timedelta(days=2)).isoformat())
    return count <= limit


async def track_voice(bot: Bot, session: AsyncSession, config: Config, quota_exhausted: bool) -> None:
    """Har bir ovozli xabardan keyin chaqiriladi."""
    day = google_day()
    count = await repo.bump_counter(session, "voice", day)
    if config.admin_id is None:
        return
    limit = config.gemini_daily_limit
    text = None
    if quota_exhausted and await repo.bump_counter(session, "voice_quota_alert", day) == 1:
        text = (
            "🚫 <b>Gemini limiti tugadi</b>\n\n"
            f"Bugun {count} ta ovozli xabar matnga aylantirildi. Hozir ovozli xabarlar ishlamayapti, "
            "yozma xabarlar ishlayveradi. Limit Toshkent vaqti bilan taxminan 12:00 da yangilanadi.\n\n"
            "Doimiy yechim: aistudio.google.com da kartani ulab, pullik tarifga o'tish."
        )
    elif count == int(limit * WARN_SHARE):
        text = (
            "⚠️ <b>Gemini limitiga yaqinlashdik</b>\n\n"
            f"Bugun {count} ta ovozli xabar matnga aylantirildi, bu taxminiy kunlik limitning "
            f"({limit}) {round(WARN_SHARE * 100)}% i. Bot zaxira modellarga o'tadi, lekin foydalanuvchilar "
            "ko'paysa, pullik tarifga o'tish kerak bo'ladi."
        )
    if text:
        try:
            await bot.send_message(config.admin_id, text)
        except TelegramAPIError:
            logger.warning("Limit haqidagi xabar adminga ketmadi", exc_info=True)
