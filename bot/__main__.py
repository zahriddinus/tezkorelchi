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
from bot.handlers.admin import setup_admin_filter
from bot.middlewares.db import DbMiddleware
from bot.services.backup import backup_loop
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
    dp = Dispatcher(storage=MemoryStorage(), config=config)  # handlerlarga `config` beriladi
    dp.update.middleware(DbMiddleware(sessionmaker, config.default_timezone))
    setup_admin_filter(config)
    dp.include_router(get_root_router())

    await bot.set_my_commands(COMMANDS)

    background = [asyncio.create_task(reminder_loop(bot, sessionmaker))]
    if config.admin_id and config.sqlite_path:
        background.append(asyncio.create_task(backup_loop(bot, config.sqlite_path, config.admin_id)))
    else:
        logging.warning("ADMIN_ID ko'rsatilmagan: kunlik zaxira Telegram'ga yuborilmaydi")

    try:
        await dp.start_polling(bot)
    finally:
        for task in background:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        await engine.dispose()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
