from html import escape

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
    Message,
)

from bot.config import Config
from bot.db.models import User
from bot.i18n import t
from bot.keyboards.callbacks import CANCEL, NOOP
from bot.keyboards.inline import lang_kb, timezone_label
from bot.keyboards.reply import main_menu
from bot.utils.telegram import safe_edit

router = Router(name="common")


def help_text(config: Config) -> str:
    return f"{t('help')}\n\n{t('voice_note')}" if config.gemini_api_key else t("help")


def start_text(name: str, user: User, config: Config) -> str:
    welcome = t("start", name=escape(name), tz=timezone_label(user.timezone))
    return "\n\n".join([welcome, help_text(config), t("privacy")])


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, user: User, config: Config) -> None:
    await state.clear()
    await message.answer(start_text(message.from_user.first_name, user, config), reply_markup=main_menu())
    await message.answer("🌐 Til / Язык / Language", reply_markup=lang_kb(start=True))


@router.message(Command("help"))
async def cmd_help(message: Message, config: Config) -> None:
    await message.answer(help_text(config), reply_markup=main_menu())


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(t("cancelled"), reply_markup=main_menu())


@router.callback_query(F.data == CANCEL)
async def cb_cancel(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await safe_edit(call.message, t("cancelled"))
    await call.answer()


@router.callback_query(F.data == NOOP)
async def cb_noop(call: CallbackQuery) -> None:
    await call.answer()


@router.inline_query()
async def inline_query(query: InlineQuery) -> None:
    """Boshqa chatda "@bot" yozilsa: botni do'stga yuborish kartochkasi.

    Botning o'z chatida "✏️ Tuzatib yozaman" tugmasi matnni yozish maydoniga qo'yadi,
    u yerda natija kerak emas: bo'sh javob, matn oddiy xabar bo'lib ketadi.
    """
    if query.chat_type == "sender" and query.query.strip():
        await query.answer([], cache_time=3600, is_personal=True)
        return
    me = await query.bot.me()
    card = InlineQueryResultArticle(
        id="share",
        title=t("share_title"),
        description=t("short_description"),
        input_message_content=InputTextMessageContent(message_text=t("description"), parse_mode=None),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=t("btn_open_bot"), url=f"https://t.me/{me.username}"),
        ]]),
    )
    await query.answer([card], cache_time=300, is_personal=True)
