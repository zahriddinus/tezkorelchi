"""Botni boshidan oxirigacha sinash: soxta Telegram, haqiqiy baza va handlerlar."""

import asyncio
import io
import itertools
from datetime import UTC, datetime, timedelta

import pytest
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import (
    AnswerCallbackQuery,
    AnswerInlineQuery,
    DeleteMessage,
    EditMessageText,
    GetMe,
    SendMessage,
    SendVoice,
)
from aiogram.types import CallbackQuery, Chat, InlineQuery, Message, PhotoSize, Update, User, Voice
from aiohttp import web
from sqlalchemy import select, text, update

from bot.config import Config
from bot.db import repo
from bot.db.base import create_db, init_db
from bot.db.models import Reminder, Task, TaskStatus
from bot.handlers import get_root_router
from bot.i18n import LOCALES, set_lang
from bot.middlewares.db import DbMiddleware
from bot.services import scheduler, stt, tts
from bot.utils.timeutils import to_local, utcnow

USER_ID = 777
TZ = "Asia/Tashkent"
CHAT = Chat(id=USER_ID, type="private")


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
        if isinstance(method, GetMe):
            return User(id=1, is_bot=True, first_name="Bot", username="tezkorelchi_bot")
        if isinstance(method, (SendMessage, SendVoice)):
            return Message(message_id=next(self.ids), date=datetime.now(UTC), chat=CHAT, text="x").as_(bot)
        return True


class App:
    """Foydalanuvchi nomidan yozadi va tugma bosadi."""

    def __init__(self, dp: Dispatcher, bot: Bot, sessions, lang: str):
        self.dp, self.bot, self.sessions = dp, bot, sessions
        self.user = User(id=USER_ID, is_bot=False, first_name="Ali", language_code=lang)
        self.updates = itertools.count(1)

    @property
    def calls(self):
        return self.bot.session.calls

    async def send(self, **content):
        self.calls.clear()
        message = Message(message_id=1, date=datetime.now(UTC), chat=CHAT, from_user=self.user, **content)
        await self.dp.feed_update(self.bot, Update(update_id=next(self.updates), message=message))

    async def say(self, value: str):
        await self.send(text=value)

    async def voice(self, duration: int = 3):
        await self.send(voice=Voice(file_id="a", file_unique_id="b", duration=duration))

    async def press(self, data: str, message_id: int = 50):
        self.calls.clear()
        message = Message(message_id=message_id, date=datetime.now(UTC), chat=CHAT, text="x")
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


def run(scenario, tmp_path, lang="uz", key=None, admin=None):
    async def main():
        engine, sessions = create_db(f"sqlite+aiosqlite:///{(tmp_path / 't.db').as_posix()}")
        await init_db(engine)
        config = Config("1:A", "x", TZ, admin, gemini_api_key=key)
        bot = Bot("1:A", session=FakeTelegram(), default=DefaultBotProperties(parse_mode="HTML"))
        dp = Dispatcher(storage=MemoryStorage(), config=config)
        dp.update.middleware(DbMiddleware(sessions, TZ))
        router = get_root_router()
        dp.include_router(router)
        try:
            app = App(dp, bot, sessions, lang)
            await app.say("/start")
            await scenario(app)
        finally:
            for child in list(router.sub_routers):  # modul routerlari keyingi testda qayta ulanadi
                child._parent_router = None
            set_lang("uz")
            await engine.dispose()

    asyncio.run(main())


@pytest.mark.parametrize(("lang", "sentence", "title", "hour"), [
    ("uz", "Majlis ertaga soat 3 da", "Majlis", 15),
    ("ru", "Совещание завтра в 3 часа", "Совещание", 15),
    ("en", "Meeting tomorrow at 3 pm", "Meeting", 15),
])
def test_add_in_one_message(tmp_path, lang, sentence, title, hour):
    async def scenario(app):
        await app.say(sentence)
        await app.press("offsets_save")
        assert LOCALES[lang]["task_saved"] in app.text
        [task] = await app.tasks()
        assert (task.title, to_local(task.due_at, TZ).hour) == (title, hour)

    run(scenario, tmp_path, lang)


@pytest.mark.parametrize("recurrence", ["", "daily"])
def test_delete_and_restore(tmp_path, recurrence):
    async def scenario(app):
        task_id = await app.new_task(recurrence=recurrence)
        await app.press(f"task:delete:{task_id}")
        assert app.buttons == [f"task:restore:{task_id}"]
        assert await app.remind(task_id) == []  # o'chirilgan ish eslatilmaydi
        await app.press(f"task:done:{task_id}")
        assert any(isinstance(c, AnswerCallbackQuery) and c.show_alert for c in app.calls)

        await app.press(f"task:restore:{task_id}")
        assert "Qaytarildi" in app.text
        [task] = await app.tasks()
        assert task.status == TaskStatus.ACTIVE
        assert len(await app.remind(task_id)) == 1

        await app.press(f"task:restore:{task_id}")  # ikkinchi marta bosilsa
        assert "Qaytarildi" not in app.text

    run(scenario, tmp_path)


def test_restored_done_task_stays_done(tmp_path):
    async def scenario(app):
        task_id = await app.new_task()
        for action in ("done", "delete", "restore"):
            await app.press(f"task:{action}:{task_id}")
        assert (await app.tasks())[0].status == TaskStatus.DONE

    run(scenario, tmp_path)


def test_deleted_task_is_purged_after_a_day(tmp_path):
    async def scenario(app):
        kept, purged = await app.new_task("A"), await app.new_task("B", recurrence="daily")
        for task_id in (kept, purged):
            await app.press(f"task:delete:{task_id}")
        async with app.sessions() as session:
            await session.execute(
                update(Task).where(Task.id == purged).values(deleted_at=utcnow() - timedelta(days=1, minutes=1))
            )
            await session.commit()
        await scheduler.purge_deleted_tasks(app.sessions)
        assert [task.id for task in await app.tasks()] == [kept]
        async with app.sessions() as session:
            assert await session.scalar(text(f"select count(*) from reminders where task_id={purged}")) == 0

    run(scenario, tmp_path)


def test_one_reminder_message_per_task(tmp_path):
    async def scenario(app):
        task_id = await app.new_task()
        await app.remind(task_id)
        assert not any(isinstance(c, DeleteMessage) for c in app.calls)
        for _ in range(3):  # har bir takror oldingisining o'rniga keladi
            previous = (await app.tasks())[0].reminder_message_id
            assert len(await app.remind(task_id)) == 1
            assert [c.message_id for c in app.calls if isinstance(c, DeleteMessage)] == [previous]

    run(scenario, tmp_path)


def test_yesterday_message_is_kept_for_recurring(tmp_path):
    async def scenario(app):
        task_id = await app.new_task(recurrence="daily")
        await app.remind(task_id)
        button = next(b for b in app.buttons if b.startswith("rdone:"))
        await app.press(button)
        await app.remind(task_id)
        assert not any(isinstance(c, DeleteMessage) for c in app.calls)

    run(scenario, tmp_path)


def test_settings_menus(tmp_path):
    async def scenario(app):
        await app.say("/settings")
        assert app.buttons == ["set:lang", "set:tz", "set:alerts", "set:digests"]
        for section, children in {
            "alerts": ["set:nag", "set:sound", "set:voice"], "digests": ["dgm:morning:0", "dgm:evening:0"],
        }.items():
            await app.press(f"set:{section}")
            assert app.buttons == [*children, "set:main"]
            for child in children:
                if child != "set:sound":
                    await app.press(child)
                    assert app.buttons[-1] == f"set:{section}"  # "Orqaga" o'z bo'limiga qaytaradi

    run(scenario, tmp_path)


def test_reading_aloud(tmp_path, monkeypatch):
    async def synthesize(text, voice):
        return b"audio"

    monkeypatch.setattr(tts, "_synthesize", synthesize)
    tts._cache.clear()

    async def scenario(app):
        await app.press("voice:madina:0")
        assert any(isinstance(c, SendVoice) for c in app.calls)  # namuna
        [reminder] = await app.remind(await app.new_task())
        assert isinstance(reminder, SendVoice) and "Dori" in reminder.caption

    run(scenario, tmp_path)


def _fake_voice(monkeypatch, *answers):
    queue = list(answers)

    async def transcribe(audio, api_key, models):
        assert (audio, api_key) == (b"ogg", "key")
        return queue.pop(0)

    async def download(self, file, *args, **kwargs):
        return io.BytesIO(b"ogg")

    monkeypatch.setattr(stt, "transcribe", transcribe)
    monkeypatch.setattr(Bot, "download", download)


def test_voice_message(tmp_path, monkeypatch):
    _fake_voice(monkeypatch, "Majlis ertaga 10:00", "Non <olish>", "ertaga", "soat 18:00 da", None, "", "/stats")

    async def scenario(app):
        await app.voice()  # hammasi bitta gapda
        assert "Eshitdim: <i>Majlis ertaga 10:00" in app.text
        await app.press("offsets_save")

        await app.voice()  # har bir qadam ovoz bilan
        assert "Non &lt;olish&gt;" in app.text
        await app.voice()
        await app.voice()
        await app.press("offsets_save")
        first, second = await app.tasks()
        assert (first.title, to_local(first.due_at, TZ).hour) == ("Majlis", 10)
        assert (second.title, to_local(second.due_at, TZ).hour) == ("Non <olish>", 18)

        for expected in ("voice_failed", "voice_empty"):
            await app.voice()
            assert app.text == LOCALES["uz"][expected]
        await app.voice()
        assert "Qachon" in app.text  # "/stats" buyruq emas, ish nomi
        await app.voice(duration=61)
        assert "juda uzun" in app.text

    run(scenario, tmp_path, key="key")


def _sent_ids(app) -> list[int]:
    return [c.message_id for c in app.calls if isinstance(c, DeleteMessage)]


def test_voice_retry(tmp_path, monkeypatch):
    """Noto'g'ri eshitildi: 🔄 bosilsa, qoralama o'chadi va bot ovozdan oldingi joyiga qaytadi."""
    _fake_voice(monkeypatch, "Obidni ertaga 13:00", "Abetdan keyin ertaga 13:00", "Non olish", "Bozor", "Kitob")
    sent = []

    async def scenario(app):
        original = app.bot.session.make_request

        async def recording(bot, method, timeout=None):
            result = await original(bot, method, timeout)
            if isinstance(result, Message):
                sent.append(result.message_id)
            return result

        app.bot.session.make_request = recording
        await app.voice()
        heard, *drafts = sent
        assert app.buttons[0] == "voice_retry" and drafts

        await app.press("voice_retry", heard)
        assert _sent_ids(app) == drafts
        assert any(isinstance(c, EditMessageText) and "qaytadan ayting" in c.text for c in app.calls)
        await app.press("voice_retry", heard)  # ikkinchi marta: eskirgan
        assert any(isinstance(c, AnswerCallbackQuery) and c.show_alert for c in app.calls)

        sent.clear()
        await app.voice()
        await app.press("offsets_save")
        assert (await app.tasks())[0].title == "Abetdan keyin"
        await app.press("voice_retry", sent[0])  # ish saqlangan: qaytarib bo'lmaydi
        assert not _sent_ids(app) and len(await app.tasks()) == 1

        sent.clear()
        await app.voice()  # "Non olish": bot sanani so'raydi
        await app.voice()  # yangi ovoz kelsa, eskisining tugmalari olinadi
        assert sent[0] in [c.message_id for c in app.calls if type(c).__name__ == "EditMessageReplyMarkup"]
        await app.press("voice_retry", sent[0])
        assert not _sent_ids(app)

    run(scenario, tmp_path, key="key")


def test_voice_fix_by_typing(tmp_path, monkeypatch):
    """✏️: eshitilgan gap "@bot gap" bo'lib qaytadi, tuzatilgani noto'g'ri qoralama o'rniga ishlanadi."""
    _fake_voice(monkeypatch, "Obidni ertaga 13:00")

    async def scenario(app):
        await app.voice()
        fix = [b for c in app.calls if hasattr(getattr(c, "reply_markup", None), "inline_keyboard")
               for row in c.reply_markup.inline_keyboard for b in row if b.switch_inline_query_current_chat]
        assert fix[0].switch_inline_query_current_chat == "Obidni ertaga 13:00"
        await app.say("@tezkorelchi_bot Obed ertaga 13:00")
        assert DeleteMessage in {type(c) for c in app.calls}
        await app.press("offsets_save")
        [task] = await app.tasks()
        assert (task.title, to_local(task.due_at, TZ).hour) == ("Obed", 13)
        await app.say("@tezkorelchi_bot #1 Yangi nom")  # nomni tahrirlash avvalgidek ishlaydi
        assert (await app.tasks())[0].title == "Yangi nom"

    run(scenario, tmp_path, key="key")


def test_bot_never_stays_silent(tmp_path):
    async def scenario(app):
        await app.voice()  # kalit sozlanmagan
        assert app.text == LOCALES["uz"]["voice_unsupported"]
        await app.send(photo=[PhotoSize(file_id="a", file_unique_id="b", width=1, height=1)])
        assert app.text == LOCALES["uz"]["only_text"]
        await app.say("/nomalum")
        assert app.text == LOCALES["uz"]["unknown_command"]
        await app.press("eskirgan")
        assert app.calls

    run(scenario, tmp_path)


SPEECH = {"candidates": [{"content": {"parts": [{"text": "o'ylash", "thought": True}, {"text": ' "Majlis\nertaga" '}]}}]}


@pytest.mark.parametrize(("answers", "expected", "asked"), [
    ([(200, SPEECH)], "Majlis ertaga", ["a"]),
    ([(200, {"candidates": [{"content": {"parts": [{"text": "NO_SPEECH"}]}}]})], "", ["a"]),
    ([(200, {"promptFeedback": {}})], None, ["a"]),  # javob bor, matn yo'q: boshqa model ham bermaydi
    ([(400, {"error": "bad"})], None, ["a"]),
    ([(503, {"error": "band"}), (404, {"error": "yo'q"}), (200, SPEECH)], "Majlis ertaga", ["a", "b", "c"]),
    ([(429, {"error": "limit"})] * 3, None, ["a", "b", "c"]),
])
def test_transcribe(monkeypatch, answers, expected, asked):
    async def scenario():
        seen, queue = {"paths": []}, list(answers)

        async def handler(request):
            seen.update(key=request.headers["x-goog-api-key"], json=await request.json())
            seen["paths"].append(request.path.strip("/"))
            status, body = queue.pop(0)
            return web.json_response(body, status=status)

        server = web.Application()
        server.router.add_post("/{model}", handler)
        runner = web.AppRunner(server)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]
        monkeypatch.setattr(stt, "API_URL", f"http://127.0.0.1:{port}/{{model}}")
        try:
            assert await stt.transcribe(b"ogg", "key", ("a", "b", "c")) == expected
        finally:
            await runner.cleanup()
        assert (seen["key"], seen["paths"]) == ("key", asked)
        assert seen["json"]["contents"][0]["parts"][1]["inline_data"] == {"mime_type": "audio/ogg", "data": "b2dn"}

    asyncio.run(scenario())


@pytest.mark.parametrize(("chat_type", "query", "card"), [
    ("private", "", True),     # boshqa odam bilan chatda "@bot": jo'natish tugmasi yo'qolmasin, kartochka chiqsin
    ("group", "salom", True),
    ("sender", "", True),
    ("sender", "Obed ertaga 13:00", False),  # ✏️ Tuzatib yozaman: oddiy matn bo'lib ketadi
])
def test_inline_share_card(tmp_path, chat_type, query, card):
    async def scenario(app):
        app.calls.clear()
        inline = InlineQuery(id="q", from_user=app.user, query=query, offset="", chat_type=chat_type)
        await app.dp.feed_update(app.bot, Update(update_id=next(app.updates), inline_query=inline))
        [answer] = [c for c in app.calls if isinstance(c, AnswerInlineQuery)]
        assert bool(answer.results) is card
        if card:
            [result] = answer.results
            assert "🎤" in result.input_message_content.message_text
            assert result.reply_markup.inline_keyboard[0][0].url == "https://t.me/tezkorelchi_bot"

    run(scenario, tmp_path)


def _reply_to(message_id: int) -> Message:
    return Message(message_id=message_id, date=datetime.now(UTC), chat=CHAT, text="x")


def test_snooze_hour_and_tomorrow(tmp_path):
    async def scenario(app):
        task_id = await app.new_task()
        [sent] = await app.remind(task_id)
        datas = [b.callback_data for row in sent.reply_markup.inline_keyboard for b in row]
        assert {f"task:snooze:{task_id}", f"task:snooze60:{task_id}", f"task:snooze1440:{task_id}"} <= set(datas)
        await app.press(f"task:snooze1440:{task_id}")
        [task] = await app.tasks()
        later = [r.remind_at for r in task.reminders if not r.sent and r.offset_minutes is None]
        assert any(abs((r - utcnow()).total_seconds() - 86400) < 60 for r in later)
        assert "Ertaga" in app.text

    run(scenario, tmp_path)


def test_reply_to_reminder_moves_task(tmp_path):
    async def scenario(app):
        task_id = await app.new_task("Doktor")
        await app.remind(task_id)
        [task] = await app.tasks()
        await app.send(text="ertaga 9:00", reply_to_message=_reply_to(task.reminder_message_id))
        [task] = await app.tasks()
        local = to_local(task.due_at, TZ)
        assert (local.date() - to_local(utcnow(), TZ).date()).days == 1 and (local.hour, local.minute) == (9, 0)
        assert "Ko'chirildi" in app.text
        assert any(not r.sent for r in task.reminders)

        await app.send(text="bilmadim", reply_to_message=_reply_to(task.reminder_message_id))
        assert "tushunmadim" in app.text

        await app.send(text="Choy ertaga 10:00", reply_to_message=_reply_to(12345))  # eslatma emas: yangi ish
        assert "Ko'chirildi" not in app.text and "offsets_save" in app.buttons

    run(scenario, tmp_path)


def test_reply_to_recurring_reminder_keeps_schedule(tmp_path):
    async def scenario(app):
        task_id = await app.new_task("Dori", recurrence="daily")
        await app.remind(task_id)
        [before] = await app.tasks()
        await app.send(text="30 daqiqadan keyin", reply_to_message=_reply_to(before.reminder_message_id))
        [task] = await app.tasks()
        assert task.due_at == before.due_at
        assert any(r.offset_minutes is None and not r.sent for r in task.reminders)
        assert "Yana eslataman" in app.text

    run(scenario, tmp_path)


def test_feedback_goes_to_admin(tmp_path):
    async def scenario(app):
        await app.say("/fikr")
        assert "bitta xabarda" in app.text
        await app.say("Zo'r bot, rahmat")
        to_admin = [c for c in app.calls if isinstance(c, SendMessage) and c.chat_id == 999]
        assert len(to_admin) == 1 and "Zo'r bot, rahmat" in to_admin[0].text
        assert "Rahmat" in app.text
        await app.say("Doktor ertaga 14:30")  # holat tozalangan: oddiy ish
        assert not [c for c in app.calls if isinstance(c, SendMessage) and c.chat_id == 999]
        await app.say("/feedback Tez yozildi")
        assert [c for c in app.calls if isinstance(c, SendMessage) and c.chat_id == 999]

    run(scenario, tmp_path, admin=999)


def test_feedback_without_admin_says_so(tmp_path):
    async def scenario(app):
        await app.say("/fikr Salom")
        assert "yuborib bo'lmadi" in app.text

    run(scenario, tmp_path)


def test_try_demo_creates_reminder_in_a_minute(tmp_path):
    async def scenario(app):
        await app.press("try_demo")
        [task] = await app.tasks()
        assert task.title == "Birinchi eslatmam 🎉" and not task.nag
        assert 50 <= (task.due_at - utcnow()).total_seconds() <= 61
        assert "1 daqiqadan keyin" in app.text
        [sent] = await app.remind(task.id)
        assert "Birinchi eslatmam" in sent.text

    run(scenario, tmp_path)
