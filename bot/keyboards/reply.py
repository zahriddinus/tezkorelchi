from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

BTN_NEW = "➕ Yangi ish"
BTN_TASKS = "📋 Ishlarim"
BTN_TODAY = "📅 Bugun"
BTN_SETTINGS = "⚙️ Sozlamalar"


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_NEW), KeyboardButton(text=BTN_TASKS)],
            [KeyboardButton(text=BTN_TODAY), KeyboardButton(text=BTN_SETTINGS)],
        ],
        resize_keyboard=True,
        input_field_placeholder="Masalan: Doktorga borish ertaga 14:30",
    )
