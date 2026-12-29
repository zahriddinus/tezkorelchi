"""Testlar asosi: soxta Telegram, haqiqiy baza va handlerlar."""

import asyncio
import io
import itertools
import re
from datetime import UTC, datetime, timedelta
from html import unescape

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import AnswerCallbackQuery, GetMe, SendMessage, SendVoice
from aiogram.types import CallbackQuery, Chat, Message, Update, User, Voice
from sqlalchemy import select, update

from bot.config import Config
from bot.db import repo
from bot.db.base import create_db, init_db
from bot.db.models import Reminder, Task
from bot.handlers import admin as admin_handlers
from bot.handlers import get_root_router
from bot.handlers.admin import setup_admin_filter
from bot.i18n import set_lang
from bot.middlewares.db import DbMiddleware
from bot.services import scheduler, stt
from bot.utils.timeutils import utcnow

USER_ID = 777
TZ = "Asia/Tashkent"
CHAT = Chat(id=USER_ID, type="private")
GROUP = Chat(id=-1001, type="supergroup", title="Oila")
NEW_GROUP = Chat(id=-1002, type="supergroup", title="Oila")  # GROUP superguruhga aylangach


def _check_limits(bot: Bot, method) -> None:
    """Haqiqiy Telegram rad etadigan so'rovni bu yerda ham rad etadi."""
    def reject(reason: str):
        raise TelegramBadRequest(method=method, message=f"Bad Request: {reason}")

    for field, limit in (("text", 4096), ("caption", 1024)):
        value = getattr(method, field, None)
        if not value or isinstance(method, AnswerCallbackQuery):
            continue
        if method.parse_mode is not None:  # parse_mode=None berilmasa, bot standart holatda HTML yuboradi
            tags = re.findall(r"<(/?)(\w+)[^>]*>", value)
            stack = []
            for closing, tag in tags:
                if not closing:
                    stack.append(tag)
                elif not stack or stack.pop() != tag:
                    reject("can't parse entities")
            if stack:
                reject("can't parse entities")
            value = unescape(re.sub(r"</?\w+[^>]*>", "", value))
        if len(value.encode("utf-16-le")) // 2 > limit:
            reject("message is too long")
    if isinstance(method, AnswerCallbackQuery) and len(method.text or "") > 200:
        reject("MESSAGE_TOO_LONG")
    rows = getattr(getattr(method, "reply_markup", None), "inline_keyboard", None) or []
    buttons = [button for row in rows for button in row]
    if len(buttons) > 100 or any(len((b.callback_data or "").encode()) > 64 for b in buttons):
        reject("BUTTON_DATA_INVALID")


class FakeTelegram(BaseSession):
    def __init__(self):
        super().__init__()
        self.calls = []
        self.ids = itertools.count(1000)

    async def close(self):
        pass

    async def stream_content(self, *args, **kwargs):
        yield b""

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        _check_limits(bot, method)
        if isinstance(method, GetMe):
            return User(id=1, is_bot=True, first_name="Bot", username="tezkorelchi_bot")
        if isinstance(method, (SendMessage, SendVoice)):
            chat = Chat(id=method.chat_id, type="supergroup" if method.chat_id < 0 else "private")
            return Message(message_id=next(self.ids), date=datetime.now(UTC), chat=chat, text="x").as_(bot)
        return True


class App:
    """Foydalanuvchi nomidan yozadi va tugma bosadi."""

    def __init__(self, dp: Dispatcher, bot: Bot, sessions, lang: str):
        self.dp, self.bot, self.sessions = dp, bot, sessions
        self.user = User(id=USER_ID, is_bot=False, first_name="Ali", language_code=lang)
        self.chat = CHAT
        self.updates = itertools.count(1)

    def act_as(self, user_id: int, name: str = "Vali", chat: Chat | None = None, username: str | None = None) -> None:
        """Boshqa odam (yoki guruh) nomidan yozish."""
        self.user = User(id=user_id, is_bot=False, first_name=name, language_code="uz", username=username)
        self.chat = chat or Chat(id=user_id, type="private")

    @property
    def calls(self):
        return self.bot.session.calls

    async def send(self, **content):
        self.calls.clear()
        message = Message(message_id=1, date=datetime.now(UTC), chat=self.chat, from_user=self.user, **content)
        await self.dp.feed_update(self.bot, Update(update_id=next(self.updates), message=message))

    async def say(self, value: str):
        await self.send(text=value)

    async def voice(self, duration: int = 3):
        await self.send(voice=Voice(file_id="a", file_unique_id="b", duration=duration))

    async def press(self, data: str, message_id: int = 50):
        self.calls.clear()
        message = Message(message_id=message_id, date=datetime.now(UTC), chat=self.chat, text="x")
        call = CallbackQuery(id="1", from_user=self.user, chat_instance="1", data=data, message=message)
        await self.dp.feed_update(self.bot, Update(update_id=next(self.updates), callback_query=call))

    @property
    def text(self) -> str:
        return "\n".join(getattr(c, "text", None) or getattr(c, "caption", None) or "" for c in self.calls)

    @property
    def buttons(self) -> list[str]:
        keyboards = [c.reply_markup for c in self.calls if hasattr(getattr(c, "reply_markup", None), "inline_keyboard")]
        return [b.callback_data for kb in keyboards for row in kb.inline_keyboard for b in row if b.callback_data]

    async def tasks(self) -> list[Task]:
        async with self.sessions() as session:
            return list((await session.execute(select(Task).order_by(Task.id))).unique().scalars())

    async def remind(self, task_id: int) -> list:
        """Navbatdagi eslatmalar vaqtini hoziroqqa suradi va yuboradi."""
        async with self.sessions() as session:
            await session.execute(
                update(Reminder).where(Reminder.task_id == task_id, Reminder.sent.is_(False))
                .values(remind_at=utcnow() - timedelta(seconds=1))
            )
            await session.commit()
        self.calls.clear()
        await scheduler.send_due_reminders(self.bot, self.sessions)
        return [c for c in self.calls if isinstance(c, (SendMessage, SendVoice))]

    async def new_task(self, title="Dori", offsets=(0,), recurrence="") -> int:
        async with self.sessions() as session:
            due = utcnow() + timedelta(seconds=60 if recurrence else -5)
            return (await repo.create_task(session, USER_ID, title, due, list(offsets), True, recurrence)).id


def run(scenario, tmp_path, lang="uz", key=None, admin=None, **settings):
    async def main():
        engine, sessions = create_db(f"sqlite+aiosqlite:///{(tmp_path / 't.db').as_posix()}")
        await init_db(engine)
        config = Config("1:A", "x", TZ, admin, gemini_api_key=key, **settings)
        bot = Bot("1:A", session=FakeTelegram(), default=DefaultBotProperties(parse_mode="HTML"))
        dp = Dispatcher(storage=MemoryStorage(), config=config)
        dp.update.middleware(DbMiddleware(sessions, TZ))
        setup_admin_filter(config)
        router = get_root_router()
        dp.include_router(router)
        try:
            app = App(dp, bot, sessions, lang)
            await app.say("/start")
            await scenario(app)
        finally:
            for child in list(router.sub_routers):  # modul routerlari keyingi testda qayta ulanadi
                child._parent_router = None
            admin_handlers.router.message._handler.filters.clear()  # admin har testda boshqa
            set_lang("uz")
            await engine.dispose()

    asyncio.run(main())


def fake_voice(monkeypatch, *answers):
    queue = list(answers)

    async def transcribe(audio, api_key, models):
        assert (audio, api_key) == (b"ogg", "key")
        return queue.pop(0)

    async def download(self, file, *args, **kwargs):
        return io.BytesIO(b"ogg")

    monkeypatch.setattr(stt, "transcribe", transcribe)
    monkeypatch.setattr(Bot, "download", download)
