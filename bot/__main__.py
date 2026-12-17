"""Botni ishga tushirish: python -m bot"""

import asyncio
import contextlib
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from bot.config import load_config
from bot.db.base import create_db, init_db
from bot.db.models import User
from bot.handlers import get_root_router
from bot.handlers.admin import setup_admin_filter
from bot.i18n import DEFAULT_LANG
from bot.middlewares.db import DbMiddleware
from bot.services.backup import backup_loop
from bot.services.digest import digest_loop
from bot.services.heartbeat import heartbeat_loop
from bot.services.profile import setup_bot_profile
from bot.services.scheduler import reminder_loop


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

    async with sessionmaker() as session:
        admin = await session.get(User, config.admin_id) if config.admin_id else None
    await setup_bot_profile(bot, config, admin.language if admin else DEFAULT_LANG)

    background = [
        asyncio.create_task(reminder_loop(bot, sessionmaker)),
        asyncio.create_task(digest_loop(bot, sessionmaker)),
    ]
    if config.admin_id and config.sqlite_path:
        background.append(asyncio.create_task(backup_loop(bot, config.sqlite_path, config.admin_id)))
    else:
        logging.warning("ADMIN_ID ko'rsatilmagan: kunlik zaxira Telegram'ga yuborilmaydi")

    if config.healthcheck_url:
        background.append(asyncio.create_task(heartbeat_loop(bot, config.healthcheck_url)))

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
