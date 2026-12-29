"""Ovozli xabar: matnga aylantiriladi va foydalanuvchi shuni yozgandek ishlanadi.

Ovoz noto'g'ri eshitilishi mumkin, shuning uchun "Eshitdim" xabari ostida ikkita tugma bor:
    🔄 Qaytadan aytaman  bot ovozdan oldingi holatga qaytadi, qoralama xabarlar o'chiriladi
    ✏️ Tuzatib yozaman   eshitilgan gap yozish maydoniga chiqadi ("@bot gap"), tuzatib yuboriladi
"""

import contextlib
import re
import weakref
from contextvars import ContextVar
from dataclasses import dataclass
from html import escape
from typing import Any

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, Update
from aiogram.utils.chat_action import ChatActionSender
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import Config
from bot.db.models import User
from bot.i18n import t
from bot.services import stt, usage
from bot.utils.telegram import safe_edit

router = Router(name="voice")
# Guruhda bot hamma ovozli xabarni eshitib o'tirmaydi (bot admin bo'lsa, ularni ham oladi)
router.message.filter(F.chat.type == "private")

MAX_SECONDS = 60
RETRY = "voice_retry"
# "✏️ Tuzatib yozaman" dan keladigan matn. "#12" bilan boshlansa, bu nomni tahrirlash (edit_task.py)
FIXED_RE = re.compile(r"^\s*@\w+bot\s+(?!#\d)(?P<text>\S.*)$", re.IGNORECASE | re.DOTALL)


@dataclass
class _Undo:
    """Ovozdan oldingi holat: qaytadan aytilsa, shunga qaytiladi."""

    heard_id: int  # "Eshitdim" xabari
    state: str | None
    data: dict[str, Any]
    after: str | None  # ovozdan keyingi holat: o'zgargan bo'lsa (masalan, ish saqlangan), qaytarib bo'lmaydi
    drafts: list[int]  # ovozga javoban yuborilgan xabarlar


_undo: dict[int, _Undo] = {}  # foydalanuvchi -> oxirgi ovozli xabar (bot qayta ishga tushsa, tugma eskiradi)
_sent: ContextVar[list[int] | None] = ContextVar("sent", default=None)


class _RecordSent(BaseRequestMiddleware):
    """Ovozga javoban yuborilgan xabarlarni yozib boradi: qaytadan aytilsa, ular o'chiriladi."""

    async def __call__(self, make_request, bot, method):
        result = await make_request(bot, method)
        sent = _sent.get()
        if sent is not None and isinstance(result, Message):
            sent.append(result.message_id)
        return result


_recording: weakref.WeakSet = weakref.WeakSet()  # _RecordSent ulangan sessiyalar


def _record_sent(bot: Bot) -> None:
    if bot.session not in _recording:
        bot.session.middleware(_RecordSent())
        _recording.add(bot.session)


def _heard_kb(text: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=t("btn_voice_retry"), callback_data=RETRY),
        InlineKeyboardButton(text=t("btn_voice_fix"), switch_inline_query_current_chat=text[:200]),
    ]])


async def _process(
    text: str, message: Message, bot: Bot, dispatcher: Dispatcher, state: FSMContext, event_update: Update
) -> None:
    """Matnni foydalanuvchi yozgandek ishlaydi: hozirgi qadamga (nom, sana, soat) o'zi tushadi."""
    _record_sent(bot)
    before_state, before_data = await state.get_state(), await state.get_data()
    heard = await message.answer(t("voice_heard", text=escape(text)), reply_markup=_heard_kb(text))

    drafts: list[int] = []
    token = _sent.set(drafts)
    try:
        typed = message.model_copy(update={"voice": None, "text": text})
        await dispatcher.feed_update(bot, event_update.model_copy(update={"message": typed}))
    finally:
        _sent.reset(token)
    _undo[message.chat.id] = _Undo(heard.message_id, before_state, before_data, await state.get_state(), drafts)


async def _undo_voice(bot: Bot, chat_id: int, state: FSMContext, heard_id: int | None = None) -> bool:
    """Ovozdan oldingi holatga qaytaradi. Kech bo'lsa (ish saqlangan, yangi ovoz kelgan) False."""
    undo = _undo.get(chat_id)
    if undo is None or (heard_id is not None and undo.heard_id != heard_id) or await state.get_state() != undo.after:
        return False
    del _undo[chat_id]
    for message_id in undo.drafts:
        with contextlib.suppress(TelegramBadRequest):
            await bot.delete_message(chat_id, message_id)
    await state.set_state(undo.state)
    await state.set_data(undo.data)
    return True


@router.message(F.voice)
async def voice_message(
    message: Message, bot: Bot, dispatcher: Dispatcher, config: Config, state: FSMContext, event_update: Update,
    session: AsyncSession, user: User,
) -> None:
    if not config.gemini_api_key:
        await message.answer(t("voice_unsupported"))
        return
    if message.voice.duration > MAX_SECONDS:
        await message.answer(t("voice_too_long", limit=MAX_SECONDS))
        return
    if not await usage.take_voice_slot(session, user, config.voice_user_daily_limit):
        await message.answer(t("voice_day_limit", limit=config.voice_user_daily_limit))
        return

    async with ChatActionSender.typing(chat_id=message.chat.id, bot=bot):
        audio = await bot.download(message.voice)
        text = await stt.transcribe(audio.read(), config.gemini_api_key, config.gemini_models)
    await usage.track_voice(bot, session, config, stt.last_quota_exhausted)
    if text is None:
        await message.answer(t("voice_failed"))
        return
    text = text.lstrip("/ ")  # ovoz bilan buyruq berilmaydi
    if not text:
        await message.answer(t("voice_empty"))
        return

    # Oldingi ovozning tugmalari endi eskirgan: ularni olib tashlaymiz
    if previous := _undo.pop(message.chat.id, None):
        with contextlib.suppress(TelegramBadRequest):
            await bot.edit_message_reply_markup(chat_id=message.chat.id, message_id=previous.heard_id)
    await _process(text, message, bot, dispatcher, state, event_update)


@router.callback_query(F.data == RETRY)
async def retry_voice(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    if not await _undo_voice(bot, call.message.chat.id, state, call.message.message_id):
        await call.answer(t("voice_retry_late"), show_alert=True)
        with contextlib.suppress(TelegramBadRequest, AttributeError):
            await call.message.edit_reply_markup(reply_markup=None)
        return
    await safe_edit(call.message, t("voice_retry"))
    await call.answer()


def _fixing(message: Message) -> bool:
    return message.chat.id in _undo and bool(FIXED_RE.match(message.text or ""))


@router.message(F.text, _fixing)
async def fixed_text(
    message: Message, bot: Bot, dispatcher: Dispatcher, state: FSMContext, event_update: Update
) -> None:
    """Tuzatilgan gap: noto'g'ri qoralama o'rniga shu ishlanadi."""
    heard_id = _undo[message.chat.id].heard_id
    text = FIXED_RE.match(message.text)["text"].strip()
    # Kech bo'lsa ham (masalan, ish saqlangan), gap oddiy xabar bo'lib ishlanadi
    await _undo_voice(bot, message.chat.id, state)
    _undo.pop(message.chat.id, None)
    with contextlib.suppress(TelegramBadRequest):
        await bot.edit_message_reply_markup(chat_id=message.chat.id, message_id=heard_id)
    typed = message.model_copy(update={"text": text})
    await dispatcher.feed_update(bot, event_update.model_copy(update={"message": typed}))
