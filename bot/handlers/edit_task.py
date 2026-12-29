"""Mavjud ishni tahrirlash: nomi, sana va vaqti, eslatmalari.

Sana/vaqt va eslatmalarni o'zgartirish uchun yangi ish qo'shish qadamlari
qayta ishlatiladi. Farqi: state'da `edit_task_id` bo'ladi va oxirida
yangi ish yaratilmaydi, mavjudi yangilanadi.
"""

import re
from html import escape

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db import repo
from bot.db.models import Task, TaskStatus, User
from bot.handlers.new_task import MAX_TITLE_LEN, ask_date, ask_offsets
from bot.handlers.tasks import allowed, allowed_by_text
from bot.i18n import t
from bot.keyboards.callbacks import EditCb
from bot.keyboards.inline import edit_menu_kb, edit_title_kb, task_card_kb
from bot.states import EditTask
from bot.utils.formatting import task_card_text
from bot.utils.recurrence import next_due_utc
from bot.utils.telegram import safe_edit
from bot.utils.timeutils import to_local, utcnow

router = Router(name="edit_task")

BOT_MENTION_RE = re.compile(r"^\s*@\w+bot\b\s*", re.IGNORECASE)
# "📝 Nomini" tugmasidan keladigan matn: "@tezkorelchi_bot #12 Yangi nom"
RENAME_RE = re.compile(r"^\s*@\w+bot\s+#(?P<id>\d+)\s*(?P<title>.*)$", re.IGNORECASE | re.DOTALL)


def _current_offsets(task: Task) -> list[int] | None:
    """Ishning hozirgi eslatma oraliqlari ("keyinroq eslat"lardan tashqari)."""
    if task.recurrence:
        return repo.task_offsets(task) or None
    offsets = sorted({r.offset_minutes for r in task.reminders if r.offset_minutes is not None})
    return offsets or None


@router.callback_query(EditCb.filter())
async def edit_action(
    call: CallbackQuery, callback_data: EditCb, state: FSMContext, session: AsyncSession, user: User
) -> None:
    task = await repo.get_task(session, user.id, callback_data.task_id)
    if task is None or task.status != TaskStatus.ACTIVE:
        await call.answer(t("edit_impossible"), show_alert=True)
        return
    if not await allowed(call, session, task):
        return

    await state.clear()

    match callback_data.field:
        case "menu":
            await safe_edit(
                call.message,
                f"{task_card_text(task, user.timezone)}\n\n{t('edit_menu')}",
                edit_menu_kb(task.id, task.title),
            )

        case "title":
            await state.set_state(EditTask.title)
            await state.update_data(edit_task_id=task.id)
            await safe_edit(
                call.message,
                t("edit_title", title=escape(task.title)),
                edit_title_kb(task.title),
            )

        case "when":
            await state.update_data(
                edit_task_id=task.id, title=task.title, offsets=_current_offsets(task), nag=task.nag,
                repeat=task.recurrence,
            )
            await ask_date(call.message, state, edit=True)

        case "offsets":
            due_at = task.due_at
            if task.recurrence and due_at <= utcnow():
                due_at = next_due_utc(task.recurrence, due_at, user.timezone, utcnow())
            if due_at <= utcnow():
                await call.answer(t("edit_passed"), show_alert=True)
                return
            await state.update_data(
                edit_task_id=task.id,
                title=task.title,
                due=to_local(due_at, user.timezone).isoformat(),
                offsets=_current_offsets(task),
                nag=task.nag,
                repeat=task.recurrence,
            )
            await ask_offsets(call.message, state, user, edit=True)

    await call.answer()


@router.message(F.text.regexp(RENAME_RE).as_("match"))
async def rename_from_input(
    message: Message, match: re.Match, state: FSMContext, session: AsyncSession, user: User
) -> None:
    """Yozish maydonidagi nom tahrirlanib yuborilganda ishlaydi (holatdan qat'i nazar)."""
    await state.clear()
    title = match["title"].strip()
    if not title:
        await message.answer(t("empty_title"))
        return
    if len(title) > MAX_TITLE_LEN:
        await message.answer(t("too_long", limit=MAX_TITLE_LEN))
        return

    task = await repo.get_task(session, user.id, int(match["id"]))
    if task is None or task.status != TaskStatus.ACTIVE:
        await message.answer(t("task_not_found"))
        return
    if not await allowed_by_text(message, session, task):
        return

    await repo.update_task(session, task, title=title)
    await message.answer(
        f"{t('task_changed')}\n\n{task_card_text(task, user.timezone)}",
        reply_markup=task_card_kb(task),
    )


@router.message(EditTask.title, F.text, ~F.text.startswith("/"))
async def edit_title(message: Message, state: FSMContext, session: AsyncSession, user: User) -> None:
    # "✏️ Eski nomni tahrirlash" tugmasidan kelgan matn oldida "@bot_username" turadi
    title = BOT_MENTION_RE.sub("", message.text).strip()
    if not title:
        await message.answer(t("empty_title"))
        return
    if len(title) > MAX_TITLE_LEN:
        await message.answer(t("too_long", limit=MAX_TITLE_LEN))
        return

    data = await state.get_data()
    await state.clear()

    task = await repo.get_task(session, user.id, data.get("edit_task_id", 0))
    if task is None:
        await message.answer(t("task_not_found"))
        return

    await repo.update_task(session, task, title=title)
    await message.answer(
        f"{t('task_changed')}\n\n{task_card_text(task, user.timezone)}",
        reply_markup=task_card_kb(task),
    )
