"""To'liq sayohat: bitta baza, bir nechta odam va guruh, birinchi /start dan guruh ko'chishigacha.

test_bot_flow.py har bir imkoniyatni alohida, toza bazada tekshiradi. Bu yerda esa hammasi ketma-ket
bitta bazada ishlaydi: imkoniyatlar bir-biriga xalaqit bermasligi shu yerda ko'rinadi.
Haqiqiy foydalanuvchilarning ma'lumotlari ishlatilmaydi.
"""

from datetime import timedelta

import pytest
from aiogram.methods import SendMessage
from harness import GROUP, NEW_GROUP, TZ, USER_ID, App, fake_voice, run
from sqlalchemy import text

from bot.db import repo
from bot.db.models import Task, TaskStatus
from bot.db.models import User as DbUser
from bot.i18n import LOCALES
from bot.services import digest, scheduler
from bot.utils.timeutils import to_local, to_utc, utcnow

FRIEND_ID, ADMIN_ID, OUTSIDER_ID = 888, 999, 555


def _me(app: App) -> None:
    app.act_as(USER_ID, "Ali", username="ali_uz")


async def _task(app: App, title: str, owner: int = USER_ID) -> Task:
    [task] = [task for task in await app.tasks() if (task.title, task.user_id) == (title, owner)]
    return task


async def _add(app: App, sentence: str, texts: dict) -> None:
    await app.say(sentence)
    assert "offsets_save" in app.buttons, app.text
    await app.press("offsets_save")
    assert texts["task_saved"] in app.text


def _sent_to(app: App, chat_id: int) -> list[str]:
    return [c.text for c in app.calls if isinstance(c, SendMessage) and c.chat_id == chat_id]


async def _first_day(app: App, words: dict, texts: dict) -> None:
    """Yangi odam: til, namuna, birinchi ish, eslatma, keyinroqqa surish, bajarish."""
    assert "Google" in app.text and "Microsoft" in app.text  # maxfiylik haqida aytilgan
    await app.say("/help")
    assert app.text
    await app.press("try_demo")
    demo = await _task(app, texts["demo_title"])
    assert len(await app.remind(demo.id)) == 1
    await app.press(f"task:done:{demo.id}")

    await _add(app, words["doctor"], texts)
    task = await _task(app, words["doctor_title"])
    assert to_local(task.due_at, TZ).hour == 14
    await app.say("/tasks")
    assert words["doctor_title"] in app.text

    for _ in range(2):  # javob berilmasa, takrorlanadi
        assert len(await app.remind(task.id)) == 1
    await app.press(f"task:snooze60:{task.id}")
    task = await _task(app, words["doctor_title"])
    waiting = [r for r in task.reminders if not r.sent]
    assert len(waiting) == 1 and waiting[0].offset_minutes is None  # takrorlar to'xtadi, bitta "keyinroq" qoldi

    await app.press(f"edit:title:{task.id}")
    await app.say(f"@tezkorelchi_bot #{task.id} {words['renamed']}")
    await app.press(f"task:done:{task.id}")
    assert (await _task(app, words["renamed"])).status == TaskStatus.DONE

    await app.say(words["cancelled"])
    await app.press("cancel")
    assert len(await app.tasks()) == 2


async def _recurring_and_digests(app: App, words: dict, texts: dict) -> None:
    await _add(app, words["daily"], texts)
    daily = await _task(app, words["daily_title"])
    assert daily.recurrence == "daily"
    await app.remind(daily.id)
    done_button = next(b for b in app.buttons if b.startswith("rdone:"))
    await app.press(done_button)
    after = await _task(app, words["daily_title"])
    assert after.status == TaskStatus.ACTIVE and after.due_at > daily.due_at

    await app.press(f"task:delete:{daily.id}")
    await app.press(f"task:restore:{daily.id}")
    assert (await _task(app, words["daily_title"])).status == TaskStatus.ACTIVE

    due = to_local(after.due_at, TZ)
    for kind, hour in (("morning", 7), ("evening", 21)):
        now = to_utc(due.replace(hour=hour, minute=1))
        async with app.sessions() as session:
            user = await session.get(DbUser, USER_ID)
            await repo.set_digest_date(session, user, kind, "")
        app.calls.clear()
        await digest.send_digests(app.bot, app.sessions, now)
        assert any(words["daily_title"] in message for message in _sent_to(app, USER_ID)), kind
        app.calls.clear()
        await digest.send_digests(app.bot, app.sessions, now)
        assert not _sent_to(app, USER_ID)  # bir kunda bir marta


async def _settings(app: App) -> None:
    await app.say("/settings")
    for button in ("set:tz", "set:alerts", "set:digests", "set:nag", "nag:interval:5", "dgs:evening:20"):
        await app.press(button)
        assert app.calls
    async with app.sessions() as session:
        user = await session.get(DbUser, USER_ID)
        assert (user.nag_interval, user.evening_hour) == (5, 20)


async def _voice(app: App) -> None:
    await app.voice()
    assert "Kitob" in app.text
    await app.press("offsets_save")
    assert (await _task(app, "Kitob")).status == TaskStatus.ACTIVE


async def _share_with_friend(app: App, words: dict) -> None:
    daily = await _task(app, words["daily_title"])
    await app.press(f"task:share:{daily.id}")
    token = (await _task(app, words["daily_title"])).share_token
    app.act_as(FRIEND_ID, "Vali", username="vali_uz")
    await app.say(f"/start t_{token}")
    assert _sent_to(app, USER_ID)  # egasiga xabar bordi
    copy = await _task(app, words["daily_title"], FRIEND_ID)
    await app.press(f"task:delete:{copy.id}")
    await app.press(f"task:delete:{daily.id}")  # birovning ishiga tega olmaydi
    _me(app)
    assert (await _task(app, words["daily_title"])).status == TaskStatus.ACTIVE


async def _group(app: App) -> None:
    """Guruh: umumiy ish, topshirilgan ish, begonaning urinishlari, superguruhga aylanish."""
    app.act_as(USER_ID, "Ali", GROUP, username="ali_uz")
    await app.say("/start")
    await app.say("/new Yig'ilish ertaga 10:00")
    await app.press("offsets_save")
    await app.say("/new @vali_uz Hisobot ertaga 17:00")
    await app.press("offsets_save")
    report = await _task(app, "Hisobot", GROUP.id)
    assert report.assignee_id == FRIEND_ID

    app.act_as(OUTSIDER_ID, "Sardor", GROUP)
    for button in (f"task:done:{report.id}", f"task:delete:{report.id}", f"edit:when:{report.id}"):
        await app.press(button)
    await app.say(f"@tezkorelchi_bot #{report.id} Boshqa nom")
    same = await _task(app, "Hisobot", GROUP.id)
    assert (same.status, same.due_at) == (TaskStatus.ACTIVE, report.due_at)

    await app.send(migrate_to_chat_id=NEW_GROUP.id)
    app.act_as(OUTSIDER_ID, "Sardor", NEW_GROUP)
    await app.send(migrate_from_chat_id=GROUP.id)
    await app.say("/tasks")
    assert "Hisobot" in app.text and "ilish" in app.text

    assert {c.chat_id for c in await app.remind(report.id)} == {NEW_GROUP.id, FRIEND_ID}
    app.act_as(FRIEND_ID, "Vali", NEW_GROUP, username="vali_uz")
    await app.press(f"task:done:{report.id}")
    assert (await _task(app, "Hisobot", NEW_GROUP.id)).status == TaskStatus.DONE
    _me(app)
    await app.say("/tasks")
    assert "Hisobot" not in app.text and "ilish" not in app.text  # shaxsiy ro'yxatga aralashmaydi


async def _admin(app: App) -> None:
    await app.say("/fikr " + "Juda uzun fikr. " * 255)
    assert len(_sent_to(app, ADMIN_ID)) == 2
    await app.say("/stats")
    assert "Statistika" not in app.text  # oddiy odamga ko'rinmaydi

    app.act_as(ADMIN_ID, "Admin")
    await app.say("/stats")
    assert "Guruhlar: 1" in app.text and "Bugun: 1 / ~500" in app.text
    await app.say("/backup")
    assert "faqat SQLite" in app.text  # sinovda baza yo'li ko'rsatilmagan


async def _nothing_broken(app: App) -> None:
    """Oxirida baza butun: egasiz qator yo'q, fon jarayonlari ham xatosiz o'tadi."""
    await scheduler.roll_over_tasks(app.sessions)
    await scheduler.purge_deleted_tasks(app.sessions)
    async with app.sessions() as session:
        for query in (
            "select count(*) from tasks where user_id not in (select id from users)",
            "select count(*) from reminders where task_id not in (select id from tasks)",
            "select count(*) from occurrences where user_id not in (select id from users)",
            f"select count(*) from users where id = {GROUP.id}",
        ):
            assert await session.scalar(text(query)) == 0, query


WORDS = {
    "uz": {
        "doctor": "Doktor ertaga 14:30", "doctor_title": "Doktor", "renamed": "Tish doktori",
        "cancelled": "Bozor ertaga 9:00", "daily": "Dori har kuni 8:00", "daily_title": "Dori",
    },
    "ru": {
        "doctor": "Врач завтра в 14:30", "doctor_title": "Врач", "renamed": "Стоматолог",
        "cancelled": "Рынок завтра в 9:00", "daily": "Лекарство каждый день в 8:00", "daily_title": "Лекарство",
    },
    "en": {
        "doctor": "Doctor tomorrow at 14:30", "doctor_title": "Doctor", "renamed": "Dentist",
        "cancelled": "Market tomorrow at 9:00", "daily": "Medicine every day at 8:00", "daily_title": "Medicine",
    },
}


@pytest.mark.parametrize("lang", WORDS)
def test_whole_journey(tmp_path, monkeypatch, lang):
    fake_voice(monkeypatch, {"uz": "Kitob ertaga 11:00", "ru": "Kitob завтра в 11:00", "en": "Kitob tomorrow at 11:00"}[lang])
    words, texts = WORDS[lang], LOCALES[lang]

    async def scenario(app):
        await _first_day(app, words, texts)
        await _recurring_and_digests(app, words, texts)
        await _settings(app)
        await _voice(app)
        await _share_with_friend(app, words)
        await _group(app)
        await _admin(app)
        await _nothing_broken(app)

    run(scenario, tmp_path, lang, key="key", admin=ADMIN_ID)


def test_many_people_at_once(tmp_path):
    """50 kishining eslatmasi bir vaqtda keldi: har kimga faqat o'ziniki va bir martadan boradi."""
    people = range(2000, 2050)

    async def scenario(app):
        for person in people:
            app.act_as(person, f"Odam {person}")
            await app.say("/start")
            async with app.sessions() as session:
                await repo.create_task(session, person, f"Ish {person}", utcnow() - timedelta(seconds=5), [0], nag=False)
        app.calls.clear()
        await scheduler.send_due_reminders(app.bot, app.sessions)
        sent = [(c.chat_id, f"Ish {c.chat_id}" in c.text) for c in app.calls if isinstance(c, SendMessage)]
        assert sorted(sent) == [(person, True) for person in people]
        app.calls.clear()
        await scheduler.send_due_reminders(app.bot, app.sessions)
        assert not app.calls

    run(scenario, tmp_path)
