from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InaccessibleMessage, InlineKeyboardMarkup, Message

MAX_MESSAGE_LEN = 4096  # Telegram'dagi bitta xabar chegarasi

AnyMessage = Message | InaccessibleMessage


async def safe_edit(message: AnyMessage, text: str, reply_markup: InlineKeyboardMarkup | None = None) -> None:
    """Xabar matnini (ovozli xabarda izohini) o'zgartiradi.

    Juda eski xabarni Telegram o'zgartirishga bermaydi (InaccessibleMessage): unda yangi xabar yuboriladi.
    """
    if isinstance(message, InaccessibleMessage):
        await message.answer(text, reply_markup=reply_markup)
        return
    try:
        if message.voice:
            await message.edit_caption(caption=text, reply_markup=reply_markup)
        else:
            await message.edit_text(text, reply_markup=reply_markup)
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e):
            raise


def message_html(message: AnyMessage, default: str) -> str:
    """Xabarning hozirgi matni. Eski xabarda matn kelmaydi, unda default qaytadi."""
    return default if isinstance(message, InaccessibleMessage) else message.html_text
