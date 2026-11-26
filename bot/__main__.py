"""Botni ishga tushirish: python -m bot"""

import asyncio
import contextlib
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

from bot.config import load_config
from bot.db.base import create_db, init_db
from bot.handlers import get_root_router
from bot.middlewares.db import DbMiddleware
from bot.services.scheduler import reminder_loop

COMMANDS = [
    BotCommand(command="new", description="➕ Yangi ish"),
    BotCommand(command="tasks", description="📋 Ishlarim"),
    BotCommand(command="today", description="📅 Bugungi ishlar"),
    BotCommand(command="settings", description="⚙️ Sozlamalar"),
    BotCommand(command="help", description="📖 Yordam"),
    BotCommand(command="cancel", description="❌ Bekor qilish"),
]


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    config = load_config()

    engine, sessionmaker = create_db(config.database_url)
    await init_db(engine)

    bot = Bot(config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    dp.update.middleware(DbMiddleware(sessionmaker, config.default_timezone))
    dp.include_router(get_root_router())

    await bot.set_my_commands(COMMANDS)
    scheduler = asyncio.create_task(reminder_loop(bot, sessionmaker))

    try:
        await dp.start_polling(bot)
    finally:
        scheduler.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await scheduler
        await engine.dispose()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
