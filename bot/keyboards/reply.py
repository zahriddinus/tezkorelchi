from contextvars import ContextVar

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from bot.i18n import t, variants

# Tugmalar hamma tilda taniladi: til almashganda eski klaviatura ekranda qolgan bo'lishi mumkin
BTN_NEW = variants("menu_new")
BTN_TASKS = variants("menu_tasks")
BTN_TODAY = variants("menu_today")
BTN_SETTINGS = variants("menu_settings")


_in_group: ContextVar[bool] = ContextVar("in_group", default=False)


def set_group(value: bool) -> None:
    """DbMiddleware chaqiradi: guruhda pastki menyu hamma a'zoga ko'rinib qolmasin."""
    _in_group.set(value)


def main_menu() -> ReplyKeyboardMarkup | None:
    if _in_group.get():
        return None
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t("menu_new")), KeyboardButton(text=t("menu_tasks"))],
            [KeyboardButton(text=t("menu_today")), KeyboardButton(text=t("menu_settings"))],
        ],
        resize_keyboard=True,
        input_field_placeholder=t("menu_placeholder"),
    )
