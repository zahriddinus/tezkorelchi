"""Botning har bir imkoniyati alohida: soxta Telegram, haqiqiy baza va handlerlar (tests/harness.py)."""

import asyncio
from datetime import UTC, datetime, timedelta
from html import unescape

import pytest
from aiogram.exceptions import TelegramMigrateToChat
from aiogram.methods import (
    AnswerCallbackQuery,
    AnswerInlineQuery,
    DeleteMessage,
    EditMessageText,
    SendMessage,
    SendVoice,
)
from aiogram.types import InlineQuery, Message, PhotoSize, Update, User
from aiohttp import web
from harness import CHAT, GROUP, NEW_GROUP, TZ, USER_ID, fake_voice, run
from sqlalchemy import text, update

from bot.config import Config
from bot.db import repo
from bot.db.models import Occurrence, Reminder, Task, TaskStatus
from bot.db.models import User as DbUser
from bot.i18n import LOCALES
from bot.services import scheduler, stt, tts
from bot.utils.timeutils import to_local, to_utc, utcnow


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


def test_voice_message(tmp_path, monkeypatch):
    fake_voice(monkeypatch, "Majlis ertaga 10:00", "Non <olish>", "ertaga", "soat 18:00 da", None, "", "/stats")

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
    fake_voice(monkeypatch, "Obidni ertaga 13:00", "Abetdan keyin ertaga 13:00", "Non olish", "Bozor", "Kitob")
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
    fake_voice(monkeypatch, "Obidni ertaga 13:00")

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
            assert stt.last_quota_exhausted is all(status == 429 for status, _ in answers)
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


# ---------- Boshqa odamga ulashish ----------

def _inline_buttons(app):
    return [b for c in app.calls if hasattr(getattr(c, "reply_markup", None), "inline_keyboard")
            for row in c.reply_markup.inline_keyboard for b in row]


async def _inline(app, query: str, chat_type: str = "private"):
    app.calls.clear()
    inline = InlineQuery(id="q", from_user=app.user, query=query, offset="", chat_type=chat_type)
    await app.dp.feed_update(app.bot, Update(update_id=next(app.updates), inline_query=inline))
    [answer] = [c for c in app.calls if isinstance(c, AnswerInlineQuery)]
    return answer.results


def test_share_task_with_friend(tmp_path):
    async def scenario(app):
        await app.say("Doktorga borish ertaga 14:30")
        await app.press("offsets_save")
        [task] = await app.tasks()
        await app.press(f"task:view:{task.id}")
        assert f"task:share:{task.id}" in app.buttons

        await app.press(f"task:share:{task.id}")
        [pick] = [b for b in _inline_buttons(app) if b.switch_inline_query]
        query = pick.switch_inline_query
        assert query.startswith("t_") and len(query) > 8

        [card] = await _inline(app, query)
        assert "Doktorga borish" in card.input_message_content.message_text
        link = card.reply_markup.inline_keyboard[0][0].url
        assert link.endswith(f"?start={query}")
        assert await _inline(app, "t_yoqkalit123") == []

        await app.say(f"/start {query}")  # egasi o'zi bossa
        assert "o'zingizning" in app.text

        app.act_as(888)
        await app.say(f"/start {query}")
        tasks = await app.tasks()
        assert len(tasks) == 2
        mine, friend = tasks
        assert (friend.user_id, friend.title, friend.due_at, friend.offsets) == (888, mine.title, mine.due_at, mine.offsets)
        assert "qo'shildi" in app.text
        assert any(isinstance(c, SendMessage) and c.chat_id == USER_ID and "qabul qildi" in c.text for c in app.calls)

        await app.say(f"/start {query}")  # ikkinchi marta qo'shilmaydi
        assert len(await app.tasks()) == 2 and "allaqachon" in app.text

    run(scenario, tmp_path)


def test_share_link_of_finished_task(tmp_path):
    async def scenario(app):
        task_id = await app.new_task()
        async with app.sessions() as session:
            token = await repo.ensure_share_token(session, await repo.get_task(session, USER_ID, task_id))
        app.act_as(888)
        await app.say(f"/start t_{token}")  # vaqti o'tgan bir martalik ish
        assert "o'tib ketgan" in app.text and len(await app.tasks()) == 1
        await app.say("/start t_boshqakalit")
        assert "topilmadi" in app.text

    run(scenario, tmp_path)


# ---------- Guruh ----------

def test_group_tasks_belong_to_group(tmp_path, monkeypatch):
    fake_voice(monkeypatch, "Majlis ertaga 10:00")

    async def scenario(app):
        app.act_as(USER_ID, "Ali", GROUP)
        await app.say("/start")
        assert "guruh" in app.text
        assert all(getattr(c, "reply_markup", None) is None for c in app.calls)  # pastki menyu yo'q

        await app.say("Bugun ob-havo zo'r")  # oddiy suhbat: bot jim
        await app.voice()
        assert not app.calls

        await app.say("/new Majlis ertaga 10:00")
        assert "offsets_save" in app.buttons
        app.act_as(888, "Vali", GROUP)  # boshqa a'zo
        await app.say("/tasks")
        app.act_as(USER_ID, "Ali", GROUP)
        await app.press("offsets_save")
        [task] = await app.tasks()
        assert task.user_id == GROUP.id and task.title == "Majlis"

        sent = await app.remind(task.id)
        assert sent and all(c.chat_id == GROUP.id for c in sent)

        app.act_as(888, "Vali", GROUP)
        await app.say("/tasks")
        assert "Majlis" in app.text

    run(scenario, tmp_path, key="key")


def test_bot_added_to_group_says_hello(tmp_path):
    from aiogram.types import ChatMemberLeft, ChatMemberMember, ChatMemberUpdated

    async def scenario(app):
        app.calls.clear()
        bot_user = User(id=1, is_bot=True, first_name="Bot")
        event = ChatMemberUpdated(
            chat=GROUP, from_user=app.user, date=datetime.now(UTC),
            old_chat_member=ChatMemberLeft(user=bot_user), new_chat_member=ChatMemberMember(user=bot_user),
        )
        await app.dp.feed_update(app.bot, Update(update_id=next(app.updates), my_chat_member=event))
        [hello] = [c for c in app.calls if isinstance(c, SendMessage)]
        assert hello.chat_id == GROUP.id and "/new" in hello.text

    run(scenario, tmp_path)


# ---------- Haftalik hisobot ----------

def test_weekly_report_on_sunday(tmp_path):
    from bot.services import digest

    async def scenario(app):
        local = to_local(utcnow(), TZ)
        sunday = (local + timedelta(days=(6 - local.weekday()) % 7 or 7)).replace(hour=21, minute=0, second=0, microsecond=0)
        now = to_utc(sunday)
        async with app.sessions() as session:
            for i, done in enumerate([True, True, True, False]):
                task = await repo.create_task(session, USER_ID, f"Ish {i}", now - timedelta(hours=i + 1), [0])
                if done:
                    await repo.mark_done(session, task)
            await repo.create_task(session, USER_ID, "O'tgan hafta", now - timedelta(days=7, hours=1), [0])
            user = await session.get(DbUser, USER_ID)

            text = await digest.evening_with_week(session, user, now)
            assert "Haftalik hisobot" in text and "5 ta ishdan 3 tasi" not in text
            assert "4 ta ishdan 3 tasi" in text
            assert "O'tgan haftadan 75% yaxshiroq" in text  # o'tgan hafta 0 / 1

            saturday = now - timedelta(days=1)
            assert "Haftalik" not in (await digest.evening_with_week(session, user, saturday) or "")

    run(scenario, tmp_path)


# ---------- Gemini limiti ----------

def test_voice_usage_alerts_admin(tmp_path):
    from bot.services import usage

    async def scenario(app):
        config = Config("1:A", "x", TZ, 999, gemini_api_key="key", gemini_daily_limit=5)
        async with app.sessions() as session:
            for _ in range(5):
                await usage.track_voice(app.bot, session, config, quota_exhausted=False)
            await usage.track_voice(app.bot, session, config, quota_exhausted=True)
            await usage.track_voice(app.bot, session, config, quota_exhausted=True)
        to_admin = [c.text for c in app.calls if isinstance(c, SendMessage) and c.chat_id == 999]
        assert len(to_admin) == 2
        assert "yaqinlashdik" in to_admin[0] and "Bugun 4 ta" in to_admin[0]
        assert "tugadi" in to_admin[1]

    run(scenario, tmp_path)


# ---------- Guruhda ishni odamga topshirish ----------

def _alerts(app) -> list[str]:
    return [c.text for c in app.calls if isinstance(c, AnswerCallbackQuery) and c.show_alert]


async def _remind_exact(app, task_id: int) -> list:
    """Faqat "aynan vaqtida" eslatmasini hozir yuboradi."""
    async with app.sessions() as session:
        await session.execute(update(Reminder).where(Reminder.task_id == task_id).values(remind_at=utcnow() + timedelta(days=9)))
        await session.execute(
            update(Reminder).where(Reminder.task_id == task_id, Reminder.offset_minutes == 0)
            .values(remind_at=utcnow() - timedelta(seconds=1))
        )
        await session.commit()
    app.calls.clear()
    await scheduler.send_due_reminders(app.bot, app.sessions)
    return [c for c in app.calls if isinstance(c, (SendMessage, SendVoice))]


def test_assign_by_username_in_group(tmp_path):
    async def scenario(app):
        app.act_as(USER_ID, "Ali", GROUP)
        await app.say("/new @vali_uz Hisobot ertaga 17:00")
        await app.press("offsets_save")
        [task] = await app.tasks()
        assert (task.title, task.assignee_username, task.assignee_id, task.creator_id) == ("Hisobot", "vali_uz", None, USER_ID)
        notice = [c.text for c in app.calls if isinstance(c, SendMessage)]
        assert any("@vali_uz" in text and "topshirildi" in text for text in notice)

        sent = await _remind_exact(app, task.id)
        assert any("Mas'ul: @vali_uz" in (getattr(c, "text", None) or c.caption) for c in sent)

        await app.say("/tasks")
        assert "👤 vali_uz" in app.text and "@vali_uz" not in app.text  # ro'yxatda belgilanmaydi

        app.act_as(555, "Sardor", GROUP, username="sardor")
        for action in ("done", "delete"):
            await app.press(f"task:{action}:{task.id}")
            assert any("zimmasida" in a for a in _alerts(app))
        await app.press(f"edit:menu:{task.id}")
        assert any("zimmasida" in a for a in _alerts(app))
        assert (await app.tasks())[0].status == TaskStatus.ACTIVE

        app.act_as(888, "Vali", GROUP, username="Vali_UZ")  # katta-kichik harf farqi muhim emas
        await app.press(f"task:done:{task.id}")
        [task] = await app.tasks()
        assert task.status == TaskStatus.DONE and task.assignee_id == 888
        assert "Bajardi: Vali" in app.text

    run(scenario, tmp_path)


def test_assign_by_reply_and_private_reminder(tmp_path):
    async def scenario(app):
        app.act_as(888, "Vali", username="vali_uz")
        await app.say("/start")  # Vali botdan shaxsan foydalanadi

        app.act_as(USER_ID, "Ali", GROUP)
        vali = User(id=888, is_bot=False, first_name="Vali")
        replied = Message(message_id=7, date=datetime.now(UTC), chat=GROUP, from_user=vali, text="Men qilaman")
        await app.send(text="/new Hisobot ertaga 17:00", reply_to_message=replied)
        await app.press("offsets_save")
        [task] = await app.tasks()
        assert (task.assignee_id, task.assignee_name) == (888, "Vali")

        sent = await _remind_exact(app, task.id)
        assert {c.chat_id for c in sent} == {GROUP.id, 888}  # guruhga va mas'ulga shaxsan
        private = [c for c in app.calls if isinstance(c, SendMessage) and c.chat_id == 888]
        assert len(private) == 1 and "Oila" in private[0].text and "Hisobot" in private[0].text

        await app.press(f"task:done:{task.id}")  # ishni bergan Ali ham yopa oladi
        assert (await app.tasks())[0].status == TaskStatus.DONE

    run(scenario, tmp_path)


def test_assign_known_user_by_username(tmp_path):
    async def scenario(app):
        app.act_as(888, "Vali", username="vali_uz")
        await app.say("/start")
        app.act_as(USER_ID, "Ali", GROUP)
        await app.say("/new @vali_uz")  # faqat odam: keyin nomini so'raydi
        await app.send(text="Hisobot ertaga 17:00", reply_to_message=_reply_to(1000))
        await app.press("offsets_save")
        [task] = await app.tasks()
        assert (task.title, task.assignee_id, task.assignee_name) == ("Hisobot", 888, "Vali")

    run(scenario, tmp_path)


@pytest.mark.parametrize(("text", "expected"), [
    ("@Vali_uz Hisobot juma 17:00", ("Hisobot juma 17:00", "Vali_uz")),
    ("Hisobot @Vali_uz juma", ("Hisobot juma", "Vali_uz")),
    ("@tezkorelchi_bot Hisobot", ("@tezkorelchi_bot Hisobot", None)),
    ("Xat yozish ali@mail.com ga", ("Xat yozish ali@mail.com ga", None)),
    ("@ab qisqa", ("@ab qisqa", None)),
])
def test_extract_username(text, expected):
    from bot.utils.assign import extract_username
    assert extract_username(text, "tezkorelchi_bot") == expected


def test_share_bot_opens_telegram_share_window(tmp_path):
    from urllib.parse import parse_qs, urlparse

    async def scenario(app):
        await app.say("/share")
        [button] = _inline_buttons(app)
        url = urlparse(button.url)
        assert (url.netloc, url.path) == ("t.me", "/share/url")
        query = parse_qs(url.query)
        assert query["url"] == ["https://t.me/tezkorelchi_bot"] and "eslatadi" in query["text"][0]

    run(scenario, tmp_path)


def test_digest_has_share_button(tmp_path):
    from bot.services import digest

    async def scenario(app):
        await app.new_task("Doktor")
        local = to_local(utcnow(), TZ)
        async with app.sessions() as session:
            user = await session.get(DbUser, USER_ID)
            for kind in ("morning", "evening"):
                await repo.set_digest_time(session, user, kind, local.hour, local.minute)
                await repo.set_digest_date(session, user, kind, "")  # vaqt o'zgarganda bugun yuborilgan deb belgilanadi
        app.calls.clear()
        await digest.send_digests(app.bot, app.sessions)
        sent = [c for c in app.calls if isinstance(c, SendMessage)]
        assert len(sent) == 2  # ertalabki va kechki
        for message in sent:
            last_row = message.reply_markup.inline_keyboard[-1]
            assert last_row[0].url.startswith("https://t.me/share/url?") and "ulashish" in last_row[0].text

    run(scenario, tmp_path)


# ---------- Topshirilgan ishni begona o'zgartira olmaydi (yozib ham) ----------

def test_outsider_cannot_change_assigned_task_by_text(tmp_path):
    async def scenario(app):
        app.act_as(USER_ID, "Ali", GROUP)
        await app.say("/new @vali_uz Hisobot ertaga 17:00")
        await app.press("offsets_save")
        [task] = await app.tasks()
        await _remind_exact(app, task.id)
        [before] = await app.tasks()
        reply = _reply_to(before.reminder_message_id)

        app.act_as(555, "Sardor", GROUP, username="sardor")
        await app.send(text="ertaga 9:00", reply_to_message=reply)
        assert "zimmasida" in app.text
        await app.say(f"@tezkorelchi_bot #{task.id} Boshqa nom")
        assert "zimmasida" in app.text
        [after] = await app.tasks()
        assert (after.title, after.due_at, after.assignee_id) == (before.title, before.due_at, None)

        app.act_as(888, "Vali", GROUP, username="vali_uz")  # mas'ulning o'zi: username bo'yicha taniladi
        await app.say(f"@tezkorelchi_bot #{task.id} Oylik hisobot")
        await app.send(text="ertaga 9:00", reply_to_message=reply)
        [after] = await app.tasks()
        assert (after.title, to_local(after.due_at, TZ).hour, after.assignee_id) == ("Oylik hisobot", 9, 888)

    run(scenario, tmp_path)


def test_anyone_can_change_unassigned_group_task(tmp_path):
    async def scenario(app):
        app.act_as(USER_ID, "Ali", GROUP)
        await app.say("/new Hisobot ertaga 17:00")
        await app.press("offsets_save")
        [task] = await app.tasks()
        app.act_as(555, "Sardor", GROUP)
        await app.say(f"@tezkorelchi_bot #{task.id} Boshqa nom")
        assert (await app.tasks())[0].title == "Boshqa nom"

    run(scenario, tmp_path)


# ---------- Guruh superguruhga aylandi: ID o'zgaradi ----------

async def _group_with_task(app) -> Task:
    app.act_as(USER_ID, "Ali", GROUP)
    await app.say("/new Hisobot ertaga 17:00")
    await app.press("offsets_save")
    [task] = await app.tasks()
    async with app.sessions() as session:
        await repo.update_nag_settings(session, await session.get(DbUser, GROUP.id), interval=7)
        await repo.set_reminder_message(session, task.id, 4321)
        session.add(Occurrence(task_id=task.id, user_id=GROUP.id, title="Hisobot", due_at=utcnow()))
        await session.commit()
    return task


async def _assert_moved(app, task: Task) -> None:
    async with app.sessions() as session:
        assert await session.get(DbUser, GROUP.id) is None
        group = await session.get(DbUser, NEW_GROUP.id)
        assert (group.nag_interval, group.timezone) == (7, TZ)
        assert await session.scalar(text(f"select user_id from occurrences where task_id={task.id}")) == NEW_GROUP.id
    [moved] = await app.tasks()
    assert (moved.id, moved.user_id, moved.reminder_message_id) == (task.id, NEW_GROUP.id, None)
    assert len(moved.reminders) == len(task.reminders)


@pytest.mark.parametrize("new_first", [False, True])
@pytest.mark.parametrize("known", [False, True])  # yangi guruhdan bu xabargacha biror gap kelganmi
def test_group_becomes_supergroup(tmp_path, new_first, known):
    async def scenario(app):
        task = await _group_with_task(app)
        if known:
            app.act_as(USER_ID, "Ali", NEW_GROUP)
            await app.say("/tasks")
        events = [(GROUP, {"migrate_to_chat_id": NEW_GROUP.id}), (NEW_GROUP, {"migrate_from_chat_id": GROUP.id})]
        for chat, content in reversed(events) if new_first else events:
            app.act_as(USER_ID, "Ali", chat)
            await app.send(**content)
            assert not app.calls
            await _assert_moved(app, task)

        app.act_as(USER_ID, "Ali", NEW_GROUP)
        await app.say("/tasks")
        assert "Hisobot" in app.text
        assert {c.chat_id for c in await app.remind(task.id)} == {NEW_GROUP.id}

    run(scenario, tmp_path)


def _refuse_old_group(app) -> None:
    """Telegram eski guruhga xabar yuborishni rad etadi va yangi ID ni aytadi."""
    original = app.bot.session.make_request

    async def make_request(bot, method, timeout=None):
        if getattr(method, "chat_id", None) == GROUP.id:
            raise TelegramMigrateToChat(method=method, message="upgraded", migrate_to_chat_id=NEW_GROUP.id)
        return await original(bot, method, timeout)

    app.bot.session.make_request = make_request


def test_reminder_follows_group_when_migration_message_was_missed(tmp_path):
    async def scenario(app):
        task = await _group_with_task(app)
        _refuse_old_group(app)
        assert await app.remind(task.id) == []
        await _assert_moved(app, task)
        app.calls.clear()
        await scheduler.send_due_reminders(app.bot, app.sessions)  # keyingi aylanish: eslatma yo'qolmagan
        assert [c.chat_id for c in app.calls if isinstance(c, SendMessage)] == [NEW_GROUP.id]

    run(scenario, tmp_path)


def test_digest_follows_group_when_migration_message_was_missed(tmp_path):
    from bot.services import digest

    async def scenario(app):
        task = await _group_with_task(app)
        now = to_utc(to_local(task.due_at, TZ).replace(hour=7, minute=5))
        async with app.sessions() as session:
            await repo.set_digest_date(session, await session.get(DbUser, GROUP.id), "morning", "")
        _refuse_old_group(app)
        await digest.send_digests(app.bot, app.sessions, now)
        await _assert_moved(app, task)
        app.calls.clear()
        await digest.send_digests(app.bot, app.sessions, now)
        assert NEW_GROUP.id in [c.chat_id for c in app.calls if isinstance(c, SendMessage)]

    run(scenario, tmp_path)


# ---------- Telegram chegaralari: uzun matnlar ----------

@pytest.mark.parametrize("feedback", ["a" * 4096, "😀" * 2048, "<&>" * 1300, "Qisqa <fikr> & gap"])
def test_long_feedback_reaches_admin_whole(tmp_path, feedback):
    async def scenario(app):
        await app.say("/fikr")
        await app.say(feedback)
        assert "Rahmat" in app.text
        to_admin = [c for c in app.calls if isinstance(c, SendMessage) and c.chat_id == 999]
        assert str(USER_ID) in to_admin[0].text
        last = to_admin[-1]
        received = last.text if last.parse_mode is None else unescape(last.text)
        assert received.endswith(feedback)

    run(scenario, tmp_path, admin=999)


def test_today_with_many_long_tasks_is_paged(tmp_path):
    async def scenario(app):
        noon = to_local(utcnow(), TZ).replace(hour=12, minute=0, second=0, microsecond=0)
        async with app.sessions() as session:
            for i in range(25):
                await repo.create_task(session, USER_ID, f"{i:02}-" + "<ш>" * 65, to_utc(noon + timedelta(minutes=i)), [0])
        await app.say("/today")
        assert "(25 ta)" in app.text and "today:1" in app.buttons
        seen = []
        for page in range(4):
            await app.press(f"today:{page}")
            seen += [f"{i:02}" for i in range(25) if f"{i:02}-&lt;" in app.text]
        assert seen == [f"{i:02}" for i in range(25)]  # hammasi ko'rinadi, takrorlanmaydi
        await app.press("today:99")  # ro'yxat shu orada qisqargan
        assert "24-&lt;" in app.text

    run(scenario, tmp_path)


def test_today_page_after_everything_is_done(tmp_path):
    async def scenario(app):
        await app.press("today:1")
        assert "Bugun uchun ishlar yo'q" in app.text

    run(scenario, tmp_path)


# ---------- Bir odamning kunlik ovoz limiti ----------

def test_voice_limit_is_per_user_and_per_day(tmp_path, monkeypatch):
    fake_voice(monkeypatch, *["Majlis ertaga 10:00"] * 4)  # limitdan oshgani Gemini'ga umuman bormaydi

    async def scenario(app):
        for _ in range(2):
            await app.voice()
            assert "Eshitdim" in app.text
        await app.voice()
        assert "Ertaga yana" in app.text and "2 ta" in app.text and "Eshitdim" not in app.text

        app.act_as(888, "Vali")  # boshqa odamga ta'sir qilmaydi
        await app.voice()
        assert "Eshitdim" in app.text

        app.act_as(USER_ID, "Ali")
        async with app.sessions() as session:  # kecha (va ancha oldin) ishlatilgan
            yesterday = (to_local(utcnow(), TZ) - timedelta(days=1)).date().isoformat()
            await session.execute(text(f"update counters set day='{yesterday}' where name='voice:{USER_ID}'"))
            await session.execute(text("insert into counters (name, day, value) values ('voice:5', '2026-01-01', 9)"))
            await session.commit()
        await app.voice()
        assert "Eshitdim" in app.text
        async with app.sessions() as session:
            assert await session.scalar(text("select count(*) from counters where name='voice:5'")) == 0
            assert await session.scalar(text("select sum(value) from counters where name='voice'")) == 4

    run(scenario, tmp_path, key="key", voice_user_daily_limit=2)


def test_start_tells_which_services_get_data(tmp_path):
    async def scenario(app):
        await app.say("/start")
        assert "Google" in app.text and "Microsoft" in app.text

    run(scenario, tmp_path)
