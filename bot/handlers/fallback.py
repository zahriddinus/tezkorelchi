"""Oxirgi chora: boshqa hech bir handler mos kelmagan tugma va xabarlar (bot jim turmasligi uchun).

Asosan bot qayta ishga tushganda (deploy) yarim qolgan "yangi ish qo'shish"
jarayoni xotiradan o'chadi, eski xabardagi tugmalar esa qoladi. Ularni bossa,
javobsiz aylanib turmasligi uchun foydalanuvchiga nima qilish kerakligini aytamiz.

Bu router get_root_router() da ENG OXIRIDA bo'lishi shart.
"""

import logging

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.i18n import t

logger = logging.getLogger(__name__)

router = Router(name="fallback")
# Guruhda tushunilmagan gapga javob yozib, suhbatga xalaqit bermaymiz
router.message.filter(F.chat.type == "private")


@router.callback_query()
async def stale_button(call: CallbackQuery, state: FSMContext) -> None:
    logger.info("Eskirgan tugma: %r (holat: %s)", call.data, await state.get_state())
    await state.clear()
    await call.answer(t("stale_button"), show_alert=True)
    # Tugmalarni olib tashlaymiz, shunda foydalanuvchi ularni qayta bosmaydi
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except (TelegramBadRequest, AttributeError):
        pass


@router.message(F.text)
async def unknown_command(message: Message) -> None:
    await message.answer(t("unknown_command"))


@router.message(
    F.photo | F.video | F.video_note | F.animation | F.sticker | F.document | F.audio | F.contact | F.location,
    ~F.media_group_id,  # albomdagi har bir rasmga alohida javob yozmaslik uchun
)
async def unsupported_message(message: Message) -> None:
    await message.answer(t("only_text"))
