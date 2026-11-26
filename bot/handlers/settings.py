from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db import repo
from bot.db.models import User
from bot.keyboards.callbacks import TzCb
from bot.keyboards.inline import TIMEZONES, timezone_kb, timezone_label
from bot.keyboards.reply import BTN_SETTINGS
from bot.utils.telegram import safe_edit
from bot.utils.timeutils import local_now

router = Router(name="settings")


def settings_text(user: User) -> str:
    return (
        "⚙️ <b>Sozlamalar</b>\n\n"
        f"🌍 Vaqt zonasi: <b>{timezone_label(user.timezone)}</b>\n"
        f"🕑 Hozirgi vaqtingiz: <b>{local_now(user.timezone):%H:%M}</b>\n\n"
        "Vaqt zonangizni tanlang:"
    )


@router.message(F.text == BTN_SETTINGS)
@router.message(Command("settings"))
async def show_settings(message: Message, state: FSMContext, user: User) -> None:
    await state.clear()
    await message.answer(settings_text(user), reply_markup=timezone_kb(user.timezone))


@router.callback_query(TzCb.filter())
async def set_tz(call: CallbackQuery, callback_data: TzCb, session: AsyncSession, user: User) -> None:
    if callback_data.name not in dict(TIMEZONES):
        await call.answer("Noma'lum vaqt zonasi", show_alert=True)
        return

    await repo.set_timezone(session, user, callback_data.name)
    await safe_edit(call.message, settings_text(user), timezone_kb(user.timezone))
    await call.answer("✅ Saqlandi")
