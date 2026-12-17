from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from bot.i18n import t, variants

# Tugmalar hamma tilda taniladi: til almashganda eski klaviatura ekranda qolgan bo'lishi mumkin
BTN_NEW = variants("menu_new")
BTN_TASKS = variants("menu_tasks")
BTN_TODAY = variants("menu_today")
BTN_SETTINGS = variants("menu_settings")


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t("menu_new")), KeyboardButton(text=t("menu_tasks"))],
            [KeyboardButton(text=t("menu_today")), KeyboardButton(text=t("menu_settings"))],
        ],
        resize_keyboard=True,
        input_field_placeholder=t("menu_placeholder"),
    )
