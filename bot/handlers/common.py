import contextlib
import logging
import re
from datetime import timedelta
from html import escape

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import JOIN_TRANSITION, ChatMemberUpdatedFilter, Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    ChatMemberUpdated,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
    Message,
)
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import Config
from bot.db import repo
from bot.db.models import Task, User
from bot.handlers.tasks import SHARE_PREFIX
from bot.i18n import t, t_in
from bot.keyboards.callbacks import CANCEL, NOOP, TRY_DEMO
from bot.keyboards.inline import cancel_kb, lang_kb, share_bot_btn, task_card_kb, timezone_label
from bot.keyboards.reply import BTN_NEW, BTN_SETTINGS, BTN_TASKS, BTN_TODAY, main_menu
from bot.middlewares.db import GROUP_TYPES
from bot.utils import recurrence
from bot.utils.formatting import task_card_text
from bot.utils.telegram import MAX_MESSAGE_LEN, safe_edit
from bot.utils.timeutils import to_local, utcnow

router = Router(name="common")
logger = logging.getLogger(__name__)

DEMO_DELAY = timedelta(minutes=1)
NEW_USER_WINDOW = timedelta(minutes=1)
SHARE_RE = re.compile(rf"{SHARE_PREFIX}(?P<token>[\w-]{{6,24}})")
MENU_BUTTONS = BTN_NEW | BTN_TASKS | BTN_TODAY | BTN_SETTINGS


class Feedback(StatesGroup):
    text = State()


def help_text(config: Config) -> str:
    return f"{t('help')}\n\n{t('voice_note')}" if config.gemini_api_key else t("help")


def start_text(name: str, user: User, config: Config) -> str:
    welcome = t("start", name=escape(name), tz=timezone_label(user.timezone))
    return "\n\n".join([welcome, help_text(config), t("privacy")])


def _in_group(message: Message) -> bool:
    return message.chat.type in GROUP_TYPES


@router.message(CommandStart(deep_link=True, magic=F.args.startswith(SHARE_PREFIX)), F.chat.type == "private")
async def start_shared(
    message: Message, state: FSMContext, command: CommandObject, session: AsyncSession,
    user: User, config: Config, bot: Bot,
) -> None:
    """Do'sti ulashgan ish: "🔔 Menga ham eslatilsin" bosilganda shu yerga keladi."""
    await state.clear()
    if utcnow() - user.created_at < NEW_USER_WINDOW:  # botga birinchi marta kirdi
        await message.answer(start_text(message.from_user.first_name, user, config), reply_markup=main_menu())

    task = await repo.get_task_by_token(session, command.args.removeprefix(SHARE_PREFIX))
    now = utcnow()
    if task is None:
        await message.answer(t("share_expired"), reply_markup=main_menu())
        return
    if task.user_id == user.id:
        await message.answer(t("share_own"), reply_markup=main_menu())
        return
    if not task.recurrence and task.due_at <= now:
        await message.answer(t("share_passed"), reply_markup=main_menu())
        return
    if await repo.has_same_task(session, user.id, task.title, task.due_at):
        await message.answer(t("share_already"), reply_markup=main_menu())
        return

    offsets = repo.task_offsets(task) or [0]
    if not task.recurrence:
        offsets = [m for m in offsets if task.due_at - timedelta(minutes=m) > now] or [0]
    copy = await repo.create_task(
        session, user.id, task.title, task.due_at, offsets, nag=task.nag, recurrence=task.recurrence
    )
    await message.answer(f"{t('share_added')}\n\n{task_card_text(copy, user.timezone)}", reply_markup=task_card_kb(copy))

    owner = task.user
    with contextlib.suppress(TelegramAPIError):  # egasi botni bloklagan bo'lishi mumkin
        await bot.send_message(owner.id, t_in(
            owner.language, "share_accepted", name=escape(message.from_user.full_name), title=escape(task.title),
        ))


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, user: User, config: Config) -> None:
    await state.clear()
    if _in_group(message):
        await message.answer(t("group_welcome"))
        return
    await message.answer(start_text(message.from_user.first_name, user, config), reply_markup=main_menu())
    await message.answer("🌐 Til / Язык / Language", reply_markup=lang_kb(start=True, demo=True))


@router.message(Command("help"))
async def cmd_help(message: Message, config: Config) -> None:
    if _in_group(message):
        await message.answer(t("group_welcome"))
        return
    await message.answer(help_text(config), reply_markup=main_menu())


@router.my_chat_member(ChatMemberUpdatedFilter(JOIN_TRANSITION), F.chat.type.in_(GROUP_TYPES))
async def added_to_group(event: ChatMemberUpdated) -> None:
    """Botni guruhga qo'shishdi: qanday ishlatishni aytamiz."""
    await event.answer(t("group_welcome"))


@router.message(Command("share"))
async def cmd_share(message: Message) -> None:
    """Telegram'ning o'z "Ulashish" oynasi: chat tanlanadi, matn tayyor, oddiy jo'natish tugmasi bilan."""
    me = await message.bot.me()
    await message.answer(t("share_bot_text"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[share_bot_btn(me.username)]]))


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(t("cancelled"), reply_markup=main_menu())


@router.callback_query(F.data == CANCEL)
async def cb_cancel(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await safe_edit(call.message, t("cancelled"))
    await call.answer()


@router.callback_query(F.data == TRY_DEMO)
async def try_demo(call: CallbackQuery, session: AsyncSession, user: User) -> None:
    """Yangi odamga eslatma qanday kelishini 1 daqiqada ko'rsatadi."""
    await repo.create_task(session, user.id, t("demo_title"), utcnow() + DEMO_DELAY, [0], nag=False)
    await call.message.edit_reply_markup(reply_markup=lang_kb(start=True))
    await call.message.answer(t("demo_created"))
    await call.answer()


# ---------- Fikr bildirish ----------

@router.message(Command("fikr", "feedback"))
async def cmd_feedback(message: Message, state: FSMContext, command: CommandObject, bot: Bot, config: Config) -> None:
    if command.args:
        await _send_feedback(message, command.args, bot, config)
        return
    await state.set_state(Feedback.text)
    await message.answer(t("feedback_ask"), reply_markup=cancel_kb())


@router.message(Feedback.text, F.text, ~F.text.startswith("/"), ~F.text.in_(MENU_BUTTONS))
async def got_feedback(message: Message, state: FSMContext, bot: Bot, config: Config) -> None:
    await state.clear()
    await _send_feedback(message, message.text, bot, config)


async def _send_feedback(message: Message, text: str, bot: Bot, config: Config) -> None:
    sender = message.from_user
    who = f'<a href="tg://user?id={sender.id}">{escape(sender.full_name)}</a>'
    if sender.username:
        who += f" (@{sender.username})"
    try:
        if config.admin_id is None:
            raise RuntimeError("ADMIN_ID yo'q")
        header = f"💬 <b>Yangi fikr</b>\n👤 {who} · {sender.id}"
        whole = f"{header}\n\n{escape(text, quote=False)}"
        if len(whole.encode("utf-16-le")) // 2 <= MAX_MESSAGE_LEN:  # Telegram emojini 2 ta belgi deb sanaydi
            await bot.send_message(config.admin_id, whole)
        else:  # uzun fikr alohida xabarda, o'z holicha ketadi: bitta xabardan kelgani uchun albatta sig'adi
            await bot.send_message(config.admin_id, header)
            await bot.send_message(config.admin_id, text, parse_mode=None)
    except (TelegramAPIError, RuntimeError):
        logger.exception("Fikrni adminga yuborib bo'lmadi")
        await message.answer(t("feedback_failed"))
        return
    await message.answer(t("feedback_thanks"), reply_markup=main_menu())


@router.callback_query(F.data == NOOP)
async def cb_noop(call: CallbackQuery) -> None:
    await call.answer()


@router.inline_query()
async def inline_query(query: InlineQuery, session: AsyncSession) -> None:
    """Boshqa chatda "@bot" yozilsa: botni do'stga yuborish kartochkasi.

    "📨 Ulashish" tugmasi "t_<kalit>" so'rovini yuboradi: unda o'sha ishning kartochkasi chiqadi.
    Botning o'z chatida "✏️ Tuzatib yozaman" tugmasi matnni yozish maydoniga qo'yadi,
    u yerda natija kerak emas: bo'sh javob, matn oddiy xabar bo'lib ketadi.
    """
    me = await query.bot.me()
    if match := SHARE_RE.fullmatch(query.query.strip()):
        task = await repo.get_task_by_token(session, match["token"])
        results = [] if task is None else [_shared_task_card(task, query.from_user.full_name, me.username)]
        await query.answer(results, cache_time=0, is_personal=True)
        return
    if query.chat_type == "sender" and query.query.strip():
        await query.answer([], cache_time=3600, is_personal=True)
        return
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


def _shared_task_card(task: Task, sender: str, bot_username: str) -> InlineQueryResultArticle:
    local = to_local(task.due_at, task.user.timezone)
    when = f"{local:%d.%m.%Y, %H:%M}"
    lines = [f"📌 <b>{escape(task.title)}</b>", f"🕑 {when}"]
    if task.recurrence:
        lines.append(f"🔄 {recurrence.label(task.recurrence)}")
    lines += ["", t("share_card_note", name=escape(sender))]
    return InlineQueryResultArticle(
        id=f"task{task.id}",
        title=t("share_task_title", title=task.title),
        description=when,
        input_message_content=InputTextMessageContent(message_text="\n".join(lines), parse_mode="HTML"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(
                text=t("btn_remind_me_too"),
                url=f"https://t.me/{bot_username}?start={SHARE_PREFIX}{task.share_token}",
            ),
        ]]),
    )
