"""Ishlar ro'yxati, ish kartasi va ish ustidagi amallar."""

import math
from datetime import UTC, datetime, timedelta
from html import escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from aiogram.types import User as TgUser
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db import repo
from bot.db.models import Task, TaskStatus, User
from bot.i18n import get_lang, t
from bot.keyboards.callbacks import DoneCb, PageCb, TaskCb, TodayPageCb
from bot.keyboards.inline import SNOOZES, due_stamp, restore_kb, task_card_kb, tasks_list_kb
from bot.keyboards.reply import BTN_TASKS, BTN_TODAY
from bot.services.parser import parse_when
from bot.utils.assign import can_manage, is_assigned, plain_name
from bot.utils.formatting import task_card_text
from bot.utils.telegram import message_html, safe_edit
from bot.utils.timeutils import fmt_dt, local_now, to_local, to_utc, utcnow

SHARE_PREFIX = "t_"  # inline so'rov va /start havolasida: t_<kalit>

router = Router(name="tasks")

PAGE_SIZE = 8


def _task_line(index: int, task: Task, tz: str) -> str:
    mark = "⚠️" if task.due_at <= utcnow() else "🔄" if task.recurrence else "📌"
    who = f" · 👤 {escape(plain_name(task))}" if is_assigned(task) else ""
    return f"{index}. {mark} {escape(task.title)}\n      🕑 {fmt_dt(to_local(task.due_at, tz))}{who}"


async def _may_change(session: AsyncSession, task: Task, person: TgUser) -> bool:
    if not can_manage(task, person):
        return False
    if is_assigned(task) and task.assignee_id is None and person.id != task.creator_id:
        await repo.set_assignee_id(session, task, person.id)  # username bo'yicha tanildi
    return True


async def allowed(call: CallbackQuery, session: AsyncSession, task: Task) -> bool:
    """Topshirilgan ishni boshqa a'zo tugma bilan o'zgartirmoqchi bo'lsa, tushuntirib rad etadi."""
    if await _may_change(session, task, call.from_user):
        return True
    await call.answer(t("assigned_only", who=plain_name(task)), show_alert=True)
    return False


async def allowed_by_text(message: Message, session: AsyncSession, task: Task) -> bool:
    """allowed() ning o'zi, lekin o'zgartirish xabar yozib so'ralganda."""
    if await _may_change(session, task, message.from_user):
        return True
    await message.answer(t("assigned_only", who=escape(plain_name(task))))
    return False


def _done_by(call: CallbackQuery, task: Task) -> str:
    """Guruhda kim bajarganini yozamiz."""
    return "\n" + t("done_by", who=escape(call.from_user.full_name)) if task.user_id < 0 else ""


async def render_tasks_page(
    session: AsyncSession, user: User, page: int
) -> tuple[str, InlineKeyboardMarkup | None]:
    total = await repo.count_active_tasks(session, user.id)
    if total == 0:
        return t("tasks_empty"), None

    pages = math.ceil(total / PAGE_SIZE)
    page = max(0, min(page, pages - 1))
    start = page * PAGE_SIZE + 1
    tasks = await repo.list_active_tasks(session, user.id, PAGE_SIZE, page * PAGE_SIZE)

    lines = [t("tasks_title", n=total) + "\n"]
    lines += [_task_line(i, task, user.timezone) for i, task in enumerate(tasks, start=start)]
    lines.append("\n" + t("tasks_footer"))
    return "\n".join(lines), tasks_list_kb(tasks, start, page, pages)


# ---------- Ro'yxatlar ----------

@router.message(F.text.in_(BTN_TASKS))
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


async def render_today_page(
    session: AsyncSession, user: User, page: int
) -> tuple[str, InlineKeyboardMarkup | None]:
    day_start = local_now(user.timezone).replace(hour=0, minute=0, second=0, microsecond=0)
    tasks = await repo.list_active_tasks_between(
        session, user.id, to_utc(day_start), to_utc(day_start + timedelta(days=1))
    )

    if not tasks:
        return t("today_empty"), None

    pages = math.ceil(len(tasks) / PAGE_SIZE)
    page = max(0, min(page, pages - 1))
    first = page * PAGE_SIZE
    shown = tasks[first:first + PAGE_SIZE]

    lines = [t("today_title", n=len(tasks)) + "\n"]
    lines += [_task_line(i, task, user.timezone) for i, task in enumerate(shown, start=first + 1)]
    return "\n".join(lines), tasks_list_kb(shown, first + 1, page, pages, TodayPageCb)


@router.message(F.text.in_(BTN_TODAY))
@router.message(Command("today"))
async def show_today(message: Message, state: FSMContext, session: AsyncSession, user: User) -> None:
    await state.clear()
    text, kb = await render_today_page(session, user, page=0)
    await message.answer(text, reply_markup=kb)


@router.callback_query(TodayPageCb.filter())
async def today_page(call: CallbackQuery, callback_data: TodayPageCb, session: AsyncSession, user: User) -> None:
    text, kb = await render_today_page(session, user, callback_data.page)
    await safe_edit(call.message, text, kb)
    await call.answer()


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
        f"{t('task_done')}\n\n📌 {escape(task.title)}\n"
        + t("next_time", when=fmt_dt(to_local(task.due_at, user.timezone))) + _done_by(call, task),
    )
    await call.answer(t("well_done"))


@router.callback_query(DoneCb.filter())
async def recurring_done(call: CallbackQuery, callback_data: DoneCb, session: AsyncSession, user: User) -> None:
    task = await repo.get_task(session, user.id, callback_data.task_id)
    if task is None:
        await call.answer(t("task_not_found"), show_alert=True)
    elif not await allowed(call, session, task):
        return
    elif task.recurrence:
        await _finish_occurrence(call, session, user, task, callback_data.due)
    else:  # shu orada bir martalik qilib tahrirlangan
        await repo.mark_done(session, task)
        await safe_edit(call.message, f"{t('task_done')}\n\n📌 <s>{escape(task.title)}</s>{_done_by(call, task)}")
        await call.answer(t("well_done"))


@router.callback_query(TaskCb.filter())
async def task_action(call: CallbackQuery, callback_data: TaskCb, session: AsyncSession, user: User) -> None:
    if callback_data.action == "restore":
        restored = await repo.restore_task(session, user.id, callback_data.task_id)
        if restored is None:  # muddati o'tgan yoki allaqachon qaytarilgan
            await call.answer(t("task_not_found"), show_alert=True)
            return
        await safe_edit(
            call.message,
            f"{t('task_restored')}\n\n{task_card_text(restored, user.timezone)}",
            task_card_kb(restored),
        )
        await call.answer()
        return

    task = await repo.get_task(session, user.id, callback_data.task_id)
    if task is None:
        await call.answer(t("task_not_found"), show_alert=True)
        return

    title = escape(task.title)
    if callback_data.action in {"done", "delete"} and not await allowed(call, session, task):
        return

    match callback_data.action:
        case "view":
            await safe_edit(call.message, task_card_text(task, user.timezone), task_card_kb(task, back=True))
            await call.answer()

        case "done" if task.recurrence:  # ish takrorlanuvchi qilinishidan oldingi xabar
            await _finish_occurrence(call, session, user, task, due_stamp(task))

        case "done":
            await repo.mark_done(session, task)
            await safe_edit(call.message, f"{t('task_done')}\n\n📌 <s>{title}</s>{_done_by(call, task)}")
            await call.answer(t("well_done"))

        case "delete":
            await repo.delete_task(session, task)
            await safe_edit(call.message, t("task_deleted", title=title), restore_kb(task.id))
            await call.answer(t("task_deleted_alert"))

        case "ack":
            await repo.stop_repeats(session, task)
            await safe_edit(
                call.message,
                f"{message_html(call.message, f'📌 <b>{title}</b>')}\n\n{t('acknowledged')}",
            )
            await call.answer(t("acknowledged_alert"))

        case action if action in SNOOZES:
            if task.status != TaskStatus.ACTIVE:
                await call.answer(t("task_closed"), show_alert=True)
                return
            remind_at = utcnow() + timedelta(minutes=SNOOZES[action])
            await repo.snooze(session, task, remind_at)
            await safe_edit(
                call.message,
                f"{message_html(call.message, f'📌 <b>{title}</b>')}\n\n"
                + t("snoozed", when=fmt_dt(to_local(remind_at, user.timezone))),
            )
            await call.answer(t("snoozed_alert"))

        case "share":
            token = await repo.ensure_share_token(session, task)
            await call.message.answer(
                t("share_pick", title=title),
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text=t("btn_share_pick"), switch_inline_query=f"{SHARE_PREFIX}{token}"),
                ]]),
            )
            await call.answer()

        case _:
            await call.answer()


# ---------- Eslatmaga javob: "ertaga 9:00" ----------

async def _replied_task(message: Message, session: AsyncSession, user: User) -> dict | bool:
    task = await repo.get_task_by_reminder_message(session, user.id, message.reply_to_message.message_id)
    return {"task": task} if task else False


@router.message(F.reply_to_message, F.text, ~F.text.startswith("/"), _replied_task)
async def reschedule_by_reply(message: Message, session: AsyncSession, user: User, task: Task) -> None:
    """Eslatmaga javob qilib yangi vaqt yozilsa, ish o'sha vaqtga ko'chadi.

    Takrorlanuvchi ishning jadvali o'zgarmaydi: faqat o'sha vaqtda yana bir marta eslatiladi.
    """
    now = local_now(user.timezone)
    when = parse_when(message.text, now, get_lang())
    if when is None:
        await message.answer(t("reply_not_understood"))
        return
    if not await allowed_by_text(message, session, task):
        return
    if when.dues:
        due = when.dues[0]
    else:  # faqat kun aytilgan: vaqti eskicha qoladi
        old = to_local(task.due_at, user.timezone)
        due = datetime.combine(when.day, old.time(), tzinfo=now.tzinfo)
    if due <= now:
        await message.answer(t("time_passed"))
        return

    title = escape(task.title)
    if task.recurrence:
        await repo.snooze(session, task, to_utc(due))
        await message.answer(f"📌 <b>{title}</b>\n\n" + t("snoozed", when=fmt_dt(due)))
        return
    offsets = [m for m in repo.task_offsets(task) if due - timedelta(minutes=m) > now] or [0]
    await repo.update_task(session, task, due_at=to_utc(due), offsets=offsets)
    await message.answer(t("task_moved", title=title, when=fmt_dt(due)))
