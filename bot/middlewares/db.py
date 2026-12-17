from typing import Any
from collections.abc import Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.db import repo
from bot.i18n import set_lang


class DbMiddleware(BaseMiddleware):
    """Har bir handlerga `session` va `user` (bazadagi foydalanuvchi) beradi, joriy tilni o'rnatadi."""

    def __init__(self, sessionmaker: async_sessionmaker, default_tz: str) -> None:
        self.sessionmaker = sessionmaker
        self.default_tz = default_tz

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with self.sessionmaker() as session:
            data["session"] = session
            tg_user = data.get("event_from_user")
            if tg_user is not None:
                data["user"] = await repo.get_or_create_user(session, tg_user, self.default_tz)
                set_lang(data["user"].language)
            return await handler(event, data)
