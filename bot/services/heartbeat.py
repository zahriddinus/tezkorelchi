"""Tashqi kuzatuv (healthchecks.io): bot sog'lom bo'lsa, har 5 daqiqada signal yuboradi.

Signal to'xtasa (server o'chgan, bot qotib qolgan), xizmat adminga email yuboradi.
"""

import asyncio
import logging
import time

import aiohttp
from aiogram import Bot

from bot.services import scheduler

logger = logging.getLogger(__name__)

PING_INTERVAL = 300  # healthchecks.io dagi Period bilan bir xil
FIRST_PING_DELAY = 20
MAX_SCHEDULER_SILENCE = 300  # eslatmalar jarayoni shuncha soniya ishlamasa, bot nosog'lom


async def send_heartbeat(bot: Bot, url: str) -> bool:
    """Eslatmalar jarayoni va Telegram aloqasi joyida bo'lsagina signal yuboradi."""
    if time.monotonic() - scheduler.last_success > MAX_SCHEDULER_SILENCE:
        logger.error("Eslatmalar jarayoni to'xtab qolgan, signal yuborilmadi")
        return False
    try:
        await bot.get_me()
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as http:
            async with http.get(url) as response:
                response.raise_for_status()
        return True
    except Exception as e:
        # Havola maxfiy, shuning uchun xato matni emas, faqat turi yoziladi
        logger.warning("Kuzatuv signali ketmadi: %s", type(e).__name__)
        return False


async def heartbeat_loop(bot: Bot, url: str) -> None:
    logger.info("Kuzatuv signali yoqildi: har %s daqiqada", PING_INTERVAL // 60)
    await asyncio.sleep(FIRST_PING_DELAY)
    while True:
        await send_heartbeat(bot, url)
        await asyncio.sleep(PING_INTERVAL)
