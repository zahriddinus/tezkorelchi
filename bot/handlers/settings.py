from pathlib import Path

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, FSInputFile, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db import repo
from bot.db.models import User
from bot.keyboards.callbacks import DigestCb, DigestMenuCb, NagCb, SettingsCb, TzCb, VoiceCb
from bot.keyboards.inline import (
    DIGEST_HOURS, DIGEST_OFF, NAG_COUNTS, NAG_INTERVALS, TIMEZONES, nag_kb, settings_kb, timezone_kb, timezone_label,
    digest_settings_kb, digest_time_kb, voice_choice_kb, voice_kb,
)
from bot.keyboards.reply import BTN_NEW, BTN_SETTINGS, BTN_TASKS, BTN_TODAY
from bot.services.parser import parse_time
from bot.services.tts import VOICES, speak_task
from bot.states import Settings
from bot.utils.telegram import safe_edit
from bot.utils.timeutils import local_now

router = Router(name="settings")

# Telegram bildirishnoma ovozi talabi: 5 soniyagacha, 300 KB gacha
ASSETS = Path(__file__).resolve().parent.parent / "assets"
SOUNDS = [  # (fayl, nomi). Mualliflik huquqi tugagan klassik ohanglar
    ("elise.mp3", "Elizaga (Betxoven)"),
    ("turk_marshi.mp3", "Turk marshi (Motsart)"),
    ("vilgelm_tell.mp3", "Vilgelm Tell (Rossini)"),
    ("betxoven_5.mp3", "5-simfoniya (Betxoven)"),
    ("big_ben.mp3", "Big Ben soati"),
]

_sound_ids: dict[str, str] = {}  # fayl -> Telegram file_id: har safar qayta yuklamaslik uchun

SOUND_HELP = (
    "🔊 <b>Budilnik ovozi</b>\n\n"
    "👆 Yuqoridagi 5 ta ovozni eshitib ko'ring va bittasini tanlang. "
    "Uni faqat mening xabarlarimga qo'ysangiz, eslatmalar boshqa chatlardan ajralib turadi:\n\n"
    "<b>1.</b> Yoqqan ovoz xabarining menyusini oching:\n"
    "   • Android: xabarning bo'sh joyiga bir marta bosing\n"
    "   • iPhone: xabarni bosib turing\n"
    "   • Kompyuter: sichqonchaning o'ng tugmasini bosing\n"
    "<b>2.</b> Menyudan <b>Save for Notifications</b> ni tanlang.\n"
    "<b>3.</b> Telefonda chat tepasidagi bot nomini bosing → <b>Notifications</b> → "
    "<b>Customize</b> → <b>Sound</b>.\n"
    "<b>4.</b> Ro'yxatdan o'sha ovozni tanlang.\n\n"
    "<i>Tugma nomlari telefoningiz va Telegram tiliga qarab biroz farq qilishi mumkin. "
    "Telefon ovozsiz yoki «Bezovta qilmang» rejimida bo'lsa, ovoz chiqmaydi.</i>"
)


DIGEST_ABOUT = {
    "morning": (
        "☀️ <b>Ertalabki xulosa</b>\n\n"
        "Har kuni kecha bajarilmay qolgan va bugun qilinadigan ishlar ro'yxatini yuboraman. "
        "Aytadigan gap bo'lmasa, bezovta qilmayman."
    ),
    "evening": (
        "🌙 <b>Kechki xulosa</b>\n\n"
        "Har kuni kechqurun kun hisobotini yuboraman: nechta ish rejada edi, nechtasi bajarildi, "
        "nechtasi yo'q va ertaga nimalar bor. "
        "Aytadigan gap bo'lmasa, bezovta qilmayman."
    ),
}


def _digest_label(user: User, kind: str) -> str:
    hour, minute = repo.digest_time(user, kind)
    return "o'chirilgan" if hour == DIGEST_OFF else f"{hour:02d}:{minute:02d}"


def digest_settings_text(user: User, kind: str) -> str:
    return f"{DIGEST_ABOUT[kind]}\n\nHolati: <b>{_digest_label(user, kind)}</b>\n\nSoat nechida yuboray?"


def _voice_label(user: User) -> str:
    return VOICES[user.voice][1] if user.voice in VOICES else "o'chirilgan"


def voice_text(user: User) -> str:
    return (
        "🗣 <b>Ish nomini o'qib berish</b>\n\n"
        "Ish vaqti kelganda eslatma ovozli xabar bo'lib keladi va ish nomini ikki marta o'qiydi. "
        "Eshitish uchun ▶️ ni bosasiz.\n\n"
        f"Holati: <b>{_voice_label(user)}</b>\n\n"
        "<i>Yoqilsa, ish nomi ovozga aylantirish uchun Microsoft xizmatiga yuboriladi.</i>"
    )


def settings_text(user: User) -> str:
    nag = (
        f"har {user.nag_interval} daqiqada, {user.nag_count} martagacha"
        if user.nag_enabled else "o'chirilgan"
    )
    return (
        "⚙️ <b>Sozlamalar</b>\n\n"
        f"🌍 Vaqt zonasi: <b>{timezone_label(user.timezone)}</b>\n"
        f"🕑 Hozirgi vaqtingiz: <b>{local_now(user.timezone):%H:%M}</b>\n"
        f"🔁 Qat'iy rejim: <b>{nag}</b>\n"
        f"🗣 Ish nomini o'qib berish: <b>{_voice_label(user)}</b>\n"
        f"☀️ Ertalabki xulosa: <b>{_digest_label(user, 'morning')}</b>\n"
        f"🌙 Kechki xulosa: <b>{_digest_label(user, 'evening')}</b>"
    )


def tz_text(user: User) -> str:
    return (
        f"🌍 Vaqt zonasi: <b>{timezone_label(user.timezone)}</b>\n"
        f"🕑 Hozirgi vaqtingiz: <b>{local_now(user.timezone):%H:%M}</b>\n\n"
        "Vaqt zonangizni tanlang:"
    )


def nag_text(user: User) -> str:
    text = (
        "🔁 <b>Qat'iy rejim</b>\n\n"
        "Ish vaqti kelganda javob bermasangiz, eslatmani takrorlayman. "
        "Istalgan tugmani bossangiz, to'xtayman.\n\n"
    )
    if user.nag_enabled:
        return text + (
            f"Holati: <b>yoqilgan</b>, har {user.nag_interval} daqiqada, "
            f"{user.nag_count} martagacha."
        )
    return text + "Holati: <b>o'chirilgan</b>. Har bir eslatma faqat bir marta keladi."


@router.message(F.text == BTN_SETTINGS)
@router.message(Command("settings"))
async def show_settings(message: Message, state: FSMContext, user: User) -> None:
    await state.clear()
    await message.answer(settings_text(user), reply_markup=settings_kb())


async def _send_voice_sample(message: Message, user: User) -> None:
    sample = await speak_task("Dori ichish", user.voice)
    if sample:
        try:
            await message.answer_voice(
                BufferedInputFile(sample, "namuna.mp3"), caption="👆 Namuna: eslatmalar shunday o'qiladi."
            )
        except TelegramBadRequest:  # foydalanuvchi ovozli xabarlarni taqiqlagan
            await message.answer(
                "⚠️ Telegram sozlamalaringizda ovozli xabarlar taqiqlangan, "
                "shuning uchun eslatmalar matn bo'lib keladi."
            )


@router.callback_query(SettingsCb.filter())
async def open_section(
    call: CallbackQuery, callback_data: SettingsCb, state: FSMContext, session: AsyncSession, user: User
) -> None:
    if await state.get_state() == Settings.digest_time:  # vaqt yozmasdan boshqa tugmani bosdi
        await state.clear()

    match callback_data.section:
        case "tz":
            await safe_edit(call.message, tz_text(user), timezone_kb(user.timezone))
        case "nag":
            await safe_edit(call.message, nag_text(user), nag_kb(user))
        case "voice":
            await safe_edit(call.message, voice_text(user), voice_kb(user))
        case "sound":
            await call.answer("Ovozlar yuborilyapti…")
            for number, (file, name) in enumerate(SOUNDS, start=1):
                sent = await call.message.answer_audio(
                    _sound_ids.get(file) or FSInputFile(ASSETS / file, filename=f"{name}.mp3"),
                    title=name,
                    performer=f"{number}-ovoz",
                    disable_notification=True,
                )
                if sent.audio:
                    _sound_ids[file] = sent.audio.file_id
            await call.message.answer(SOUND_HELP)
            await repo.set_sound_tips_left(session, user, 0)
            return  # tugmaga javob yuqorida berilgan
        case "voice_on":  # ish saqlangandan keyingi taklifdagi tugma
            await safe_edit(
                call.message,
                "🗣 <b>Qaysi ovoz o'qib bersin?</b>\n\nTanlang, darrov namuna yuboraman.",
                voice_choice_kb(user.voice),
            )
        case "nosound":
            await repo.set_sound_tips_left(session, user, 0)
            await safe_edit(
                call.message,
                "👌 Mayli. Keyin kerak bo'lsa: <b>⚙️ Sozlamalar</b> da 🗣 va 🔊 tugmalari bor.",
            )
        case _:
            await safe_edit(call.message, settings_text(user), settings_kb())
    await call.answer()


@router.callback_query(TzCb.filter())
async def set_tz(call: CallbackQuery, callback_data: TzCb, session: AsyncSession, user: User) -> None:
    if callback_data.name not in dict(TIMEZONES):
        await call.answer("Noma'lum vaqt zonasi", show_alert=True)
        return

    await repo.set_timezone(session, user, callback_data.name)
    await safe_edit(call.message, tz_text(user), timezone_kb(user.timezone))
    await call.answer("✅ Saqlandi")


@router.callback_query(NagCb.filter())
async def set_nag(call: CallbackQuery, callback_data: NagCb, session: AsyncSession, user: User) -> None:
    field, value = callback_data.field, callback_data.value
    if field == "enabled":
        await repo.update_nag_settings(session, user, enabled=bool(value))
    elif field == "interval" and value in NAG_INTERVALS:
        await repo.update_nag_settings(session, user, interval=value)
    elif field == "count" and value in NAG_COUNTS:
        await repo.update_nag_settings(session, user, count=value)
    else:
        await call.answer("Noma'lum qiymat", show_alert=True)
        return

    await safe_edit(call.message, nag_text(user), nag_kb(user))
    await call.answer("✅ Saqlandi")


@router.callback_query(VoiceCb.filter())
async def set_voice(call: CallbackQuery, callback_data: VoiceCb, session: AsyncSession, user: User) -> None:
    name = callback_data.name
    if name != "off" and name not in VOICES:
        await call.answer("Noma'lum ovoz", show_alert=True)
        return

    await repo.set_voice(session, user, "" if name == "off" else name)
    if callback_data.tip and user.voice:
        await repo.set_sound_tips_left(session, user, 0)
        await safe_edit(
            call.message,
            f"✅ <b>Yoqildi: {_voice_label(user)}</b>\n\n"
            "Vaqti kelganda ish nomini o'qib beraman: ▶️ ni bosib eshitasiz.\n"
            "O'chirish: <b>⚙️ Sozlamalar → 🗣 Ish nomini o'qib berish</b>",
            voice_choice_kb(user.voice),
        )
    else:
        await safe_edit(call.message, voice_text(user), voice_kb(user))
    await call.answer("✅ Saqlandi")

    await _send_voice_sample(call.message, user)


@router.callback_query(DigestMenuCb.filter(F.kind.in_(set(DIGEST_HOURS))))
async def open_digest(call: CallbackQuery, callback_data: DigestMenuCb, state: FSMContext, user: User) -> None:
    kind = callback_data.kind
    if callback_data.typing:
        await state.set_state(Settings.digest_time)
        await state.set_data({"kind": kind})
        example = "07:45" if kind == "morning" else "21:30"
        await safe_edit(
            call.message,
            f"⌨️ <b>Xulosa soat nechida kelsin?</b>\n\nYozing, masalan: <code>{example}</code>",
            digest_time_kb(kind),
        )
    else:
        if await state.get_state() == Settings.digest_time:  # vaqt yozmasdan orqaga qaytdi
            await state.clear()
        await safe_edit(
            call.message, digest_settings_text(user, kind), digest_settings_kb(kind, *repo.digest_time(user, kind))
        )
    await call.answer()


@router.callback_query(DigestCb.filter(F.kind.in_(set(DIGEST_HOURS))))
async def set_digest(call: CallbackQuery, callback_data: DigestCb, session: AsyncSession, user: User) -> None:
    kind, hour = callback_data.kind, callback_data.hour
    if hour not in (*DIGEST_HOURS[kind], DIGEST_OFF):
        await call.answer("Noma'lum soat", show_alert=True)
        return
    await repo.set_digest_time(session, user, kind, hour)
    await safe_edit(call.message, digest_settings_text(user, kind), digest_settings_kb(kind, hour, 0))
    await call.answer("✅ Saqlandi")


@router.message(
    Settings.digest_time, F.text, ~F.text.startswith("/"), ~F.text.in_({BTN_NEW, BTN_TASKS, BTN_TODAY})
)
async def typed_digest_time(message: Message, state: FSMContext, session: AsyncSession, user: User) -> None:
    kind = (await state.get_data())["kind"]
    parsed = parse_time(message.text)
    if parsed is None:
        await message.answer(
            "🤔 Vaqtni tushunmadim. Masalan: <code>07:45</code> yoki <code>21:30</code>",
            reply_markup=digest_time_kb(kind),
        )
        return
    await state.clear()
    await repo.set_digest_time(session, user, kind, *parsed)
    await message.answer(
        "✅ <b>Saqlandi!</b>\n\n" + digest_settings_text(user, kind),
        reply_markup=digest_settings_kb(kind, *parsed),
    )
