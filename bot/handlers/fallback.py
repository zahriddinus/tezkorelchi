"""Oxirgi chora: boshqa hech bir handler mos kelmagan tugma bosilishlari.

Asosan bot qayta ishga tushganda (deploy) yarim qolgan "yangi ish qo'shish"
jarayoni xotiradan o'chadi, eski xabardagi tugmalar esa qoladi. Ularni bossa,
javobsiz aylanib turmasligi uchun foydalanuvchiga nima qilish kerakligini aytamiz.

Bu router get_root_router() da ENG OXIRIDA bo'lishi shart.
"""

import logging

from aiogram import Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

logger = logging.getLogger(__name__)

router = Router(name="fallback")

STALE_TEXT = (
    "⌛ Bu tugma eskirgan (bot yangilangan bo'lishi mumkin).\n\n"
    "Qaytadan boshlang: ➕ Yangi ish yoki 📋 Ishlarim."
)


@router.callback_query()
async def stale_button(call: CallbackQuery, state: FSMContext) -> None:
    logger.info("Eskirgan tugma: %r (holat: %s)", call.data, await state.get_state())
    await state.clear()
    await call.answer(STALE_TEXT, show_alert=True)
    # Tugmalarni olib tashlaymiz, shunda foydalanuvchi ularni qayta bosmaydi
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except (TelegramBadRequest, AttributeError):
        pass
