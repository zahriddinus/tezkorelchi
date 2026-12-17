from html import escape

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineQuery, Message

from bot.keyboards.callbacks import CANCEL, NOOP
from bot.keyboards.inline import timezone_label
from bot.keyboards.reply import main_menu
from bot.db.models import User
from bot.utils.telegram import safe_edit

router = Router(name="common")

HELP_TEXT = (
    "📖 <b>Qanday ishlatiladi?</b>\n\n"
    "<b>1-usul (oson):</b> ➕ <b>Yangi ish</b> tugmasini bosing, "
    "keyin bot nima qilishni so'raydi.\n\n"
    "<b>2-usul (tez):</b> bitta xabarda yozing:\n"
    "• <code>Doktorga borish ertaga 14:30</code>\n"
    "• <code>Majlis dushanba soat 3 da</code>\n"
    "• <code>Tug'ilgan kun 25-dekabr 10:00</code>\n"
    "• <code>Choy ichish 30 daqiqadan keyin</code>\n"
    "• <code>Dori ichish har kuni 21:00</code>\n"
    "• <code>Ingliz tili har dushanba 18:00</code>\n"
    "• <code>Kvartira to'lovi har oy 5 10:00</code>\n\n"
    "Keyin qachon eslatishni tanlaysiz. O'zgartirmasangiz: 2 soat, 1 soat, "
    "15 daqiqa oldin va aynan vaqtida eslataman.\n\n"
    "🔁 Vaqti kelganda javob bermasangiz, yana bir necha marta eslataman. "
    "Buni ⚙️ Sozlamalarda o'zgartirsa yoki o'chirsa bo'ladi.\n\n"
    "☀️ Har kuni 07:00 da kecha qolgan va bugungi ishlaringizni, 🌙 21:00 da esa kun natijasi va ertangi "
    "rejani yuboraman (vaqtini Sozlamalarda o'zgartirasiz).\n\n"
    "<b>Buyruqlar:</b>\n"
    "/new — yangi ish\n"
    "/tasks — ishlarim\n"
    "/today — bugungi ishlar\n"
    "/settings — vaqt zonasi, ovozlar, takrorlash, xulosalar\n"
    "/cancel — bekor qilish"
)


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, user: User) -> None:
    await state.clear()
    await message.answer(
        f"👋 Salom, <b>{escape(message.from_user.first_name)}</b>!\n\n"
        "Men ishlaringizni eslatib turaman ⏰\n"
        "Nima qilmoqchi ekaningizni va qachonligini yozing. "
        "Vaqti yaqinlashganda sizga xabar beraman.\n\n"
        f"🌍 Vaqt zonangiz: {timezone_label(user.timezone)} "
        "(⚙️ Sozlamalar bo'limida o'zgartirsa bo'ladi)\n\n" + HELP_TEXT + "\n\n"
        "🔒 <i>Ishlaringiz faqat eslatma yuborish uchun saqlanadi "
        "va boshqa hech kimga berilmaydi. Faqat 🗣 o'qib berishni o'zingiz yoqsangiz, "
        "ish nomi ovoz tayyorlash uchun Microsoft xizmatiga yuboriladi.</i>",
        reply_markup=main_menu(),
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(HELP_TEXT, reply_markup=main_menu())


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("❌ Bekor qilindi.", reply_markup=main_menu())


@router.callback_query(F.data == CANCEL)
async def cb_cancel(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await safe_edit(call.message, "❌ Bekor qilindi.")
    await call.answer()


@router.callback_query(F.data == NOOP)
async def cb_noop(call: CallbackQuery) -> None:
    await call.answer()


@router.inline_query()
async def inline_noop(query: InlineQuery) -> None:
    """'✏️ Eski nomni tahrirlash' tugmasi matnni yozish maydoniga qo'yadi.
    Inline natija kerak emas, shuning uchun bo'sh javob qaytaramiz."""
    await query.answer([], cache_time=3600, is_personal=True)
