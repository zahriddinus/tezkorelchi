"""Yangi ish qo'shish: nom -> sana -> soat -> eslatish vaqtlari -> saqlash."""

from datetime import date, datetime, timedelta
from html import escape
from zoneinfo import ZoneInfo

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db import repo
from bot.db.models import User
from bot.keyboards.callbacks import (
    NAG_TOGGLE, OFFSETS_SAVE, TIME_BACK, TIME_MANUAL, CalCb, DateCb, OffsetCb, RepeatCb,
    TimeCb,
)
from bot.keyboards.inline import (
    calendar_kb, cancel_kb, date_kb, manual_time_kb, offsets_kb, repeat_kb, repeat_options,
    sound_tip_kb, task_card_kb, tasks_list_kb, time_kb,
)
from bot.keyboards.reply import BTN_NEW
from bot.services.parser import BadDateError, parse_task, parse_time, parse_when
from bot.states import NewTask
from bot.utils import recurrence
from bot.utils.formatting import task_card_text
from bot.utils.telegram import safe_edit
from bot.utils.timeutils import fmt_date, fmt_dt, local_now, to_utc

router = Router(name="new_task")

MAX_TITLE_LEN = 200
TIME_PRESETS = [(8, 0), (9, 0), (10, 0), (12, 0), (14, 0), (16, 0), (18, 0), (20, 0)]
OFFSET_OPTIONS = [1440, 180, 120, 60, 30, 15, 10, 0]  # daqiqalarda
SOUND_TIP = "💡 <b>Ixtiyoriy:</b> eslatmalarni kuchaytirishni xohlaysizmi?\n\n"
VOICE_TIP_LINE = (
    "🗣 Vaqti kelganda ish nomini ovoz chiqarib o'qiyman "
    "<i>(ovozni Microsoft xizmati tayyorlaydi, ish nomi unga yuboriladi)</i>.\n"
)
SOUND_TIP_END = (
    "🔊 Eslatmalar budilnik ohangi bilan keladi.\n\n"
    "Hech narsa tanlamasangiz ham, vaqtida eslataman."
)
DEFAULT_OFFSETS = [120, 60, 15, 0]  # o'zgartirilmasa: 2 soat, 1 soat, 15 daqiqa oldin va aynan vaqtida


async def _show(message: Message, text: str, kb, edit: bool) -> None:
    if edit:
        await safe_edit(message, text, kb)
    else:
        await message.answer(text, reply_markup=kb)


# ---------- Qadamlar ----------

async def ask_date(message: Message, state: FSMContext, edit: bool = False) -> None:
    data = await state.get_data()
    await state.set_state(NewTask.date)
    text = (
        f"📌 <b>{escape(data['title'])}</b>\n\n"
        "📅 <b>Qachon?</b>\nTanlang yoki sanani yozing (masalan <code>28.11</code>)."
    )
    await _show(message, text, date_kb(), edit)


async def ask_time(message: Message, state: FSMContext, user: User, edit: bool) -> None:
    data = await state.get_data()
    day = date.fromisoformat(data["date"])
    now = local_now(user.timezone)

    presets = [
        (h, m) for h, m in TIME_PRESETS
        if data.get("repeat") or day > now.date() or (h, m) > (now.hour, now.minute)
    ]

    await state.set_state(NewTask.time)
    text = (
        f"📌 <b>{escape(data['title'])}</b>\n"
        + (f"🔄 {recurrence.label(data['repeat'])}\n\n" if data.get("repeat")
           else f"📅 {fmt_date(day, now.date())}\n\n") +
        "🕑 <b>Soat nechida?</b>\n"
        "Tayyor vaqtlardan tanlang yoki o'zingiz yozing (masalan <code>14:30</code>)."
    )
    await _show(message, text, time_kb(presets), edit)


async def ask_offsets(message: Message, state: FSMContext, user: User, edit: bool) -> None:
    data = await state.get_data()
    due = datetime.fromisoformat(data["due"])
    now = local_now(user.timezone)

    # O'tib ketgan eslatma vaqtlarini ko'rsatmaymiz
    # (takrorlanuvchi ishda ular keyingi safar ishlaydi, shuning uchun hammasi ko'rinadi)
    repeat = data.get("repeat", "")
    dues = [due, *map(datetime.fromisoformat, data.get("more_dues", []))]
    available = [m for m in OFFSET_OPTIONS if repeat or max(dues) - timedelta(minutes=m) > now]

    selected = data.get("offsets")
    if selected is None:
        selected = [m for m in DEFAULT_OFFSETS if m in available] or [0]
        await state.update_data(offsets=selected, offsets_auto=True)

    nag = data.get("nag", True)
    # Takrorlash faqat "aynan vaqtida" eslatmasiga tegishli
    show_nag = user.nag_enabled and 0 in selected
    nag_hint = (
        f"\n\n🔁 Vaqti kelganda javob bermasangiz, har {user.nag_interval} daqiqada "
        f"yana {user.nag_count} martagacha eslataman."
        if show_nag and nag else ""
    )

    await state.set_state(NewTask.offsets)
    text = (
        f"📌 <b>{escape(data['title'])}</b>\n"
        + "".join(f"🕑 {fmt_dt(d)}\n" for d in dues)
        + (f"🔄 {recurrence.label(repeat)}\n" if repeat else "") +
        "\n🔔 <b>Qachon eslatay?</b>\nBir nechtasini tanlashingiz mumkin." + nag_hint
    )
    await _show(message, text, offsets_kb(available, set(selected), nag if show_nag else None, repeat), edit)


async def set_time(message: Message, state: FSMContext, user: User, hour: int, minute: int, edit: bool) -> bool:
    """Soatni saqlaydi. Vaqt o'tib ketgan bo'lsa False qaytaradi."""
    data = await state.get_data()
    day = date.fromisoformat(data["date"])
    due = datetime(day.year, day.month, day.day, hour, minute, tzinfo=ZoneInfo(user.timezone))

    repeat = data.get("repeat", "")
    if repeat:
        repeat = recurrence.move_to(repeat, day)
        due = recurrence.first_due(repeat, due, local_now(user.timezone))
        await state.update_data(repeat=repeat)
    elif due <= local_now(user.timezone):
        return False

    await state.update_data(due=due.isoformat())
    if "edit_task_id" not in data:  # tahrirlashda eski eslatmalar tanlovi saqlanib qoladi
        await state.update_data(offsets=None)
    await ask_offsets(message, state, user, edit)
    return True


# ---------- 1. Boshlash va nom ----------

@router.message(F.text == BTN_NEW)
@router.message(Command("new"))
async def start_new(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(NewTask.title)
    await message.answer(
        "📝 <b>Qanday ish?</b>\nNomini yozing.\n\n"
        "💡 Bir xabarda ham yozsa bo'ladi: <code>Doktorga borish ertaga 14:30</code>",
        reply_markup=cancel_kb(),
    )


# ---------- 2. Sana ----------

@router.callback_query(NewTask.date, DateCb.filter())
async def picked_date(call: CallbackQuery, callback_data: DateCb, state: FSMContext, user: User) -> None:
    today = local_now(user.timezone).date()

    if callback_data.value == "calendar":
        await call.message.edit_reply_markup(reply_markup=calendar_kb(today.year, today.month, today))
        await call.answer()
        return

    shift = {"today": 0, "tomorrow": 1, "after": 2}[callback_data.value]
    await state.update_data(date=(today + timedelta(days=shift)).isoformat())
    await ask_time(call.message, state, user, edit=True)
    await call.answer()


@router.callback_query(NewTask.date, CalCb.filter())
async def calendar_action(call: CallbackQuery, callback_data: CalCb, state: FSMContext, user: User) -> None:
    today = local_now(user.timezone).date()

    if callback_data.action == "nav":
        await call.message.edit_reply_markup(
            reply_markup=calendar_kb(callback_data.year, callback_data.month, today)
        )
    elif callback_data.action == "back":
        await call.message.edit_reply_markup(reply_markup=date_kb())
    elif callback_data.action == "day":
        picked = date(callback_data.year, callback_data.month, callback_data.day)
        if picked < today:
            await call.answer("Bu sana o'tib ketgan", show_alert=True)
            return
        await state.update_data(date=picked.isoformat())
        await ask_time(call.message, state, user, edit=True)

    await call.answer()


@router.message(NewTask.date, F.text)
async def typed_date(message: Message, state: FSMContext, user: User) -> None:
    now = local_now(user.timezone)
    when = parse_when(message.text, now)

    if when is None:
        await message.answer("🤔 Sanani tushunmadim. Masalan: <code>28.11</code>, <code>ertaga</code> yoki <code>dushanba</code>")
        return
    due = when.dues[0] if when.dues else None
    picked = due.date() if due else when.day
    if picked < now.date() or (due and due <= now):
        await message.answer("⏳ Bu vaqt o'tib ketgan. Boshqa sana kiriting.")
        return

    await state.update_data(date=picked.isoformat())
    if due:  # "ertaga 14:30": soatni qayta so'ramaymiz
        await set_time(message, state, user, due.hour, due.minute, edit=False)
    else:
        await ask_time(message, state, user, edit=False)


# ---------- 3. Soat ----------

@router.callback_query(NewTask.time, TimeCb.filter())
async def picked_time(call: CallbackQuery, callback_data: TimeCb, state: FSMContext, user: User) -> None:
    ok = await set_time(call.message, state, user, callback_data.hour, callback_data.minute, edit=True)
    if ok:
        await call.answer()
    else:
        await call.answer("Bu vaqt o'tib ketgan", show_alert=True)


@router.callback_query(NewTask.time, F.data == TIME_MANUAL)
async def manual_time(call: CallbackQuery, state: FSMContext, user: User) -> None:
    data = await state.get_data()
    day = date.fromisoformat(data["date"])
    today = local_now(user.timezone).date()
    await safe_edit(
        call.message,
        f"📌 <b>{escape(data['title'])}</b>\n"
        f"📅 {fmt_date(day, today)}\n\n"
        "⌨️ <b>Vaqtni yozing:</b>\n"
        "Masalan: <code>14:30</code>, <code>9:15</code> yoki shunchaki <code>18</code>",
        manual_time_kb(),
    )
    await call.answer()


@router.callback_query(NewTask.time, F.data == TIME_BACK)
async def manual_time_back(call: CallbackQuery, state: FSMContext, user: User) -> None:
    await ask_time(call.message, state, user, edit=True)
    await call.answer()


@router.message(NewTask.time, F.text)
async def typed_time(message: Message, state: FSMContext, user: User) -> None:
    parsed = parse_time(message.text)
    if parsed is None:
        await message.answer(
            "🤔 Vaqtni tushunmadim. Masalan: <code>14:30</code>, <code>9:15</code> yoki <code>18</code>"
        )
        return

    if not await set_time(message, state, user, *parsed, edit=False):
        await message.answer("⏳ Bu vaqt o'tib ketgan. Boshqa vaqt kiriting.")


# ---------- 4. Eslatish vaqtlari va saqlash ----------

@router.callback_query(NewTask.offsets, OffsetCb.filter())
async def toggle_offset(call: CallbackQuery, callback_data: OffsetCb, state: FSMContext, user: User) -> None:
    data = await state.get_data()
    selected = set(data.get("offsets") or [])
    selected ^= {callback_data.minutes}  # bor bo'lsa olib tashlaydi, yo'q bo'lsa qo'shadi
    await state.update_data(offsets=sorted(selected), offsets_auto=False)
    await ask_offsets(call.message, state, user, edit=True)
    await call.answer()


@router.callback_query(NewTask.offsets, F.data == NAG_TOGGLE)
async def toggle_nag(call: CallbackQuery, state: FSMContext, user: User) -> None:
    data = await state.get_data()
    await state.update_data(nag=not data.get("nag", True))
    await ask_offsets(call.message, state, user, edit=True)
    await call.answer()


@router.callback_query(NewTask.offsets, RepeatCb.filter())
async def choose_repeat(call: CallbackQuery, callback_data: RepeatCb, state: FSMContext, user: User) -> None:
    data = await state.get_data()
    due = datetime.fromisoformat(data["due"]).astimezone(ZoneInfo(user.timezone))

    if callback_data.value == "menu":
        await safe_edit(
            call.message,
            f"📌 <b>{escape(data['title'])}</b>\n🕑 {fmt_dt(due)}\n\n🔄 <b>Qanday takrorlansin?</b>",
            repeat_kb(data.get("repeat", ""), due.date()),
        )
        await call.answer()
        return

    options = repeat_options(due.date())
    if callback_data.value in options:
        repeat = options[callback_data.value]
        dues = [due] + [
            datetime.fromisoformat(d).astimezone(ZoneInfo(user.timezone)) for d in data.get("more_dues", [])
        ]
        if repeat:  # masalan, shanbada "ish kunlari" tanlansa, birinchisi dushanbada
            dues = sorted(recurrence.first_due(repeat, d, local_now(user.timezone)) for d in dues)
        await state.update_data(
            repeat=repeat, due=dues[0].isoformat(), more_dues=[d.isoformat() for d in dues[1:]]
        )
        if data.get("offsets_auto"):  # foydalanuvchi o'zi tanlamagan: standart tanlov qayta hisoblanadi
            await state.update_data(offsets=None)
    await ask_offsets(call.message, state, user, edit=True)
    await call.answer()


def _valid_offsets(offsets: list[int], due: datetime, repeat: str, now: datetime) -> list[int]:
    """O'tib ketgan eslatmalarni tashlaydi (takrorlanuvchi ishda ular keyingi safar ishlaydi)."""
    return [m for m in offsets if repeat or due - timedelta(minutes=m) > now]


@router.callback_query(NewTask.offsets, F.data == OFFSETS_SAVE)
async def save_task(call: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    data = await state.get_data()
    now = local_now(user.timezone)
    repeat = data.get("repeat", "")
    dues = [datetime.fromisoformat(d) for d in (data["due"], *data.get("more_dues", []))]
    if repeat:
        dues = [recurrence.first_due(repeat, d.astimezone(ZoneInfo(user.timezone)), now) for d in dues]
    dues = [d for d in dues if d > now]

    if not dues:
        await state.clear()
        await safe_edit(call.message, "⏳ Vaqt o'tib ketdi. Ishni qaytadan qo'shing.")
        await call.answer()
        return

    selected = data.get("offsets") or []
    if not any(_valid_offsets(selected, d, repeat, now) for d in dues):
        await call.answer("Kamida bitta eslatma vaqtini tanlang", show_alert=True)
        return

    nag = data.get("nag", True)
    edit_task_id = data.get("edit_task_id")
    if edit_task_id:  # mavjud ishni tahrirlash
        task = await repo.get_task(session, user.id, edit_task_id)
        if task is None:
            await state.clear()
            await safe_edit(call.message, "🤷 Bu ish topilmadi (o'chirilgan bo'lishi mumkin).")
            await call.answer()
            return
        await repo.update_task(
            session, task, title=data["title"], due_at=to_utc(dues[0]),
            offsets=_valid_offsets(selected, dues[0], repeat, now), nag=nag, recurrence=repeat,
        )
        tasks = [task]
        header = "✏️ <b>O'zgartirildi!</b>"
    else:  # yangi ish ("8:00 va 20:00" bo'lsa, har bir vaqt alohida ish)
        tasks = []
        for due in dues:
            offsets = _valid_offsets(selected, due, repeat, now) or [0]
            created = await repo.create_task(session, user.id, data["title"], to_utc(due), offsets, nag, repeat)
            # Karta matni foydalanuvchi sozlamasiga qaraydi, yangi obyektda bu bog'lanish hali yuklanmagan
            tasks.append(await repo.get_task(session, user.id, created.id))
        header = "✅ <b>Saqlandi!</b>" if len(tasks) == 1 else f"✅ <b>{len(tasks)} ta ish saqlandi!</b>"

    await state.clear()
    await safe_edit(
        call.message,
        "\n\n".join([header, *(task_card_text(t, user.timezone) for t in tasks)]),
        task_card_kb(tasks[0]) if len(tasks) == 1 else tasks_list_kb(tasks, 1, 0, 1),
    )
    await call.answer("Saqlandi ✅")

    if not edit_task_id and user.sound_tips_left > 0:
        offer_voice = not user.voice
        await call.message.answer(
            SOUND_TIP + (VOICE_TIP_LINE if offer_voice else "") + SOUND_TIP_END,
            reply_markup=sound_tip_kb(with_voice=offer_voice),
        )
        await repo.set_sound_tips_left(session, user, user.sound_tips_left - 1)


@router.message(StateFilter(NewTask.date, NewTask.offsets), F.text)
async def use_buttons_hint(message: Message) -> None:
    await message.answer("👆 Iltimos, yuqoridagi tugmalardan birini tanlang.")


# ---------- Oddiy matn: tezkor qo'shish ----------
# Muhim: bu handler eng oxirida turishi kerak.

@router.message(NewTask.title, F.text, ~F.text.startswith("/"))
@router.message(StateFilter(None), F.text, ~F.text.startswith("/"))
async def got_text(message: Message, state: FSMContext, user: User) -> None:
    text = message.text.strip()
    if len(text) > MAX_TITLE_LEN:
        await message.answer(f"✂️ Juda uzun. {MAX_TITLE_LEN} ta belgidan qisqaroq yozing.")
        return

    now = local_now(user.timezone)
    try:
        task = parse_task(text, now)
    except BadDateError:
        await message.answer(
            "🤔 Sanani tushunmadim: bunday kun yo'q yoki bir nechta sana yozilgan.\n"
            "Bitta aniq sana yozing. Masalan: <code>Majlis 25-dekabr 10:00</code>"
        )
        return

    if not task.title:  # "har kuni 21:00": ish nomi yozilmagan
        await message.answer("📝 Ish nomini ham yozing. Masalan: <code>Dori ichish har kuni 21:00</code>")
        return

    if task.dues:
        if task.dues[0] <= now:  # "bugun 9:00" yoki o'tgan yil
            await message.answer("⏳ Bu vaqt o'tib ketgan. Boshqa vaqt kiriting.")
            return
        due, *more = (d.isoformat() for d in task.dues)
        await state.update_data(title=task.title, due=due, more_dues=more, offsets=None, repeat=task.repeat)
        await ask_offsets(message, state, user, edit=False)
        return

    await state.update_data(title=task.title, repeat=task.repeat, more_dues=[])
    if task.day is None:  # faqat nom yozilgan
        await ask_date(message, state)
    elif task.day < now.date():
        await message.answer("⏳ Bu sana o'tib ketgan. Boshqa sana kiriting.")
        await ask_date(message, state)
    else:  # "Majlis ertaga": faqat soat yetishmayapti
        await state.update_data(date=task.day.isoformat())
        await ask_time(message, state, user, edit=False)
