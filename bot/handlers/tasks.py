"""Ishlar ro'yxati, ish kartasi va ish ustidagi amallar."""

import math
from datetime import UTC, datetime, timedelta
from html import escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db import repo
from bot.db.models import Task, TaskStatus, User
from bot.keyboards.callbacks import DoneCb, PageCb, TaskCb
from bot.keyboards.inline import SNOOZE_MINUTES, due_stamp, task_card_kb, tasks_list_kb
from bot.keyboards.reply import BTN_TASKS, BTN_TODAY
from bot.utils.formatting import task_card_text
from bot.utils.telegram import message_html, safe_edit
from bot.utils.timeutils import fmt_dt, local_now, to_local, to_utc, utcnow

router = Router(name="tasks")

PAGE_SIZE = 8
EMPTY_TEXT = (
    "📭 Hozircha rejalashtirilgan ishlar yo'q.\n\n"
    "Yangi ish qo'shish uchun <b>➕ Yangi ish</b> tugmasini bosing."
)


def _task_line(index: int, task: Task, tz: str) -> str:
    mark = "⚠️" if task.due_at <= utcnow() else "🔄" if task.recurrence else "📌"
    return f"{index}. {mark} {escape(task.title)}\n      🕑 {fmt_dt(to_local(task.due_at, tz))}"


async def render_tasks_page(
    session: AsyncSession, user: User, page: int
) -> tuple[str, InlineKeyboardMarkup | None]:
    total = await repo.count_active_tasks(session, user.id)
    if total == 0:
        return EMPTY_TEXT, None

    pages = math.ceil(total / PAGE_SIZE)
    page = max(0, min(page, pages - 1))
    start = page * PAGE_SIZE + 1
    tasks = await repo.list_active_tasks(session, user.id, PAGE_SIZE, page * PAGE_SIZE)

    lines = [f"📋 <b>Ishlarim</b> ({total} ta)\n"]
    lines += [_task_line(i, t, user.timezone) for i, t in enumerate(tasks, start=start)]
    lines.append("\nBatafsil ko'rish uchun ishni tanlang 👇")
    return "\n".join(lines), tasks_list_kb(tasks, start, page, pages)


# ---------- Ro'yxatlar ----------

@router.message(F.text == BTN_TASKS)
@router.message(Command("tasks"))
async def show_tasks(message: Message, state: FSMContext, session: AsyncSession, user: User) -> None:
    await state.clear()
    text, kb = await render_tasks_page(session, user, page=0)
    await message.answer(text, reply_markup=kb)


@router.callback_query(PageCb.filter())
async def tasks_page(call: CallbackQuery, callback_data: PageCb, session: AsyncSession, user: User) -> None:
    text, kb = await render_tasks_page(session, user, callback_data.page)
    await safe_edit(call.message, text, kb)
    await call.answer()


@router.message(F.text == BTN_TODAY)
@router.message(Command("today"))
async def show_today(message: Message, state: FSMContext, session: AsyncSession, user: User) -> None:
    await state.clear()
    day_start = local_now(user.timezone).replace(hour=0, minute=0, second=0, microsecond=0)
    tasks = await repo.list_active_tasks_between(
        session, user.id, to_utc(day_start), to_utc(day_start + timedelta(days=1))
    )

    if not tasks:
        await message.answer("☀️ Bugun uchun ishlar yo'q. Dam oling!")
        return

    lines = [f"📅 <b>Bugungi ishlar</b> ({len(tasks)} ta)\n"]
    lines += [_task_line(i, t, user.timezone) for i, t in enumerate(tasks, start=1)]
    await message.answer("\n".join(lines), reply_markup=tasks_list_kb(tasks, 1, 0, 1))


# ---------- Ish ustidagi amallar ----------

async def _finish_occurrence(
    call: CallbackQuery, session: AsyncSession, user: User, task: Task, due: int
) -> None:
    """Takrorlanuvchi ish bajarildi: o'chmaydi, navbatdagi vaqtga o'tadi."""
    if due == due_stamp(task):
        await repo.advance_task(session, task, done=True)
    else:  # eski xabar: ish allaqachon keyingi safarga o'tgan
        await repo.drop_snoozed(session, task)
        due_at = datetime.fromtimestamp(due, UTC).replace(tzinfo=None) if due else None
        await repo.mark_occurrence_done(session, task, due_at)
    await safe_edit(
        call.message,
        f"✅ <b>Bajarildi!</b>\n\n📌 {escape(task.title)}\n"
        f"🔄 Keyingisi: <b>{fmt_dt(to_local(task.due_at, user.timezone))}</b>",
    )
    await call.answer("Barakalla! 👏")


@router.callback_query(DoneCb.filter())
async def recurring_done(call: CallbackQuery, callback_data: DoneCb, session: AsyncSession, user: User) -> None:
    task = await repo.get_task(session, user.id, callback_data.task_id)
    if task is None:
        await call.answer("Bu ish topilmadi (o'chirilgan bo'lishi mumkin).", show_alert=True)
    elif task.recurrence:
        await _finish_occurrence(call, session, user, task, callback_data.due)
    else:  # shu orada bir martalik qilib tahrirlangan
        await repo.mark_done(session, task)
        await safe_edit(call.message, f"✅ <b>Bajarildi!</b>\n\n📌 <s>{escape(task.title)}</s>")
        await call.answer("Barakalla! 👏")


@router.callback_query(TaskCb.filter())
async def task_action(call: CallbackQuery, callback_data: TaskCb, session: AsyncSession, user: User) -> None:
    task = await repo.get_task(session, user.id, callback_data.task_id)
    if task is None:
        await call.answer("Bu ish topilmadi (o'chirilgan bo'lishi mumkin).", show_alert=True)
        return

    title = escape(task.title)

    match callback_data.action:
        case "view":
            await safe_edit(call.message, task_card_text(task, user.timezone), task_card_kb(task, back=True))
            await call.answer()

        case "done" if task.recurrence:  # ish takrorlanuvchi qilinishidan oldingi xabar
            await _finish_occurrence(call, session, user, task, due_stamp(task))

        case "done":
            await repo.mark_done(session, task)
            await safe_edit(call.message, f"✅ <b>Bajarildi!</b>\n\n📌 <s>{title}</s>")
            await call.answer("Barakalla! 👏")

        case "delete":
            await repo.delete_task(session, task)
            await safe_edit(call.message, f"🗑 O'chirildi: <s>{title}</s>")
            await call.answer("O'chirildi")

        case "ack":
            await repo.stop_repeats(session, task)
            await safe_edit(
                call.message,
                f"{message_html(call.message, f'📌 <b>{title}</b>')}\n\n👌 <i>Ko'rdingiz. Ish ro'yxatda qoldi.</i>",
            )
            await call.answer("Yaxshi, boshqa takrorlamayman 👌")

        case "snooze":
            if task.status != TaskStatus.ACTIVE:
                await call.answer("Bu ish allaqachon yopilgan.", show_alert=True)
                return
            await repo.snooze(session, task, SNOOZE_MINUTES)
            await safe_edit(
                call.message,
                f"{message_html(call.message, f'📌 <b>{title}</b>')}\n\n⏰ <i>{SNOOZE_MINUTES} daqiqadan keyin yana eslataman.</i>",
            )
            await call.answer("Mayli 👌")

        case _:
            await call.answer()
