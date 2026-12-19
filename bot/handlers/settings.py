from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, FSInputFile, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import Config
from bot.db import repo
from bot.db.models import User
from bot.handlers.common import start_text
from bot.i18n import LANGUAGES, get_lang, set_lang, t
from bot.keyboards.callbacks import DigestCb, DigestMenuCb, LangCb, NagCb, SettingsCb, TzCb, VoiceCb
from bot.keyboards.inline import (
    DIGEST_HOURS, DIGEST_OFF, NAG_COUNTS, NAG_INTERVALS, TIMEZONES, alerts_kb, digests_kb, nag_kb, settings_kb, timezone_kb, timezone_label,
    digest_settings_kb, digest_time_kb, lang_kb, voice_choice_kb, voice_kb,
)
from bot.keyboards.reply import BTN_NEW, BTN_SETTINGS, BTN_TASKS, BTN_TODAY, main_menu
from bot.services.parser import parse_time
from bot.services.profile import set_chat_commands
from bot.services.tts import VOICES, speak_task
from bot.states import Settings
from bot.utils.telegram import safe_edit
from bot.utils.timeutils import local_now

router = Router(name="settings")

# Telegram bildirishnoma ovozi talabi: 5 soniyagacha, 300 KB gacha
ASSETS = Path(__file__).resolve().parent.parent / "assets"
SOUNDS = ["elise", "turk_marshi", "vilgelm_tell", "betxoven_5", "big_ben"]  # huquqi tugagan klassik ohanglar

# (til, fayl) -> Telegram file_id: har safar qayta yuklamaslik uchun. Nomi har tilda boshqa
_sound_ids: dict[tuple[str, str], str] = {}


def _state(value: str) -> str:
    return t("state", value=value)


def _digest_label(user: User, kind: str) -> str:
    hour, minute = repo.digest_time(user, kind)
    return t("state_off") if hour == DIGEST_OFF else f"{hour:02d}:{minute:02d}"


def digest_settings_text(user: User, kind: str) -> str:
    return "\n\n".join([t(f"digest_about_{kind}"), _state(_digest_label(user, kind)), t("digest_ask")])


def _voice_label(user: User) -> str:
    return t("voices").get(user.voice, t("state_off"))


def voice_text(user: User) -> str:
    return "\n\n".join([t("voice_about"), _state(_voice_label(user)), t("voice_privacy")])


def _now_row(user: User) -> str:
    return t("row_now", value=f"{local_now(user.timezone):%H:%M}")


def _alert_rows(user: User) -> list[str]:
    nag = t("nag_value", interval=user.nag_interval, count=user.nag_count) if user.nag_enabled else t("state_off")
    return [t("row_nag", value=nag), t("row_voice", value=_voice_label(user))]


def _digest_rows(user: User) -> list[str]:
    return [t(f"row_{kind}", value=_digest_label(user, kind)) for kind in DIGEST_HOURS]


def alerts_text(user: User) -> str:
    return "\n".join([t("alerts_title") + "\n", *_alert_rows(user)])


def digests_text(user: User) -> str:
    return "\n".join([t("digests_title") + "\n", *_digest_rows(user)])


def settings_text(user: User) -> str:
    return "\n".join([
        t("settings_title") + "\n",
        t("row_lang", value=LANGUAGES[get_lang()]),
        t("row_tz", value=timezone_label(user.timezone)),
        _now_row(user),
        *_alert_rows(user),
        *_digest_rows(user),
    ])


def tz_text(user: User) -> str:
    return f"{t('row_tz', value=timezone_label(user.timezone))}\n{_now_row(user)}\n\n{t('ask_tz')}"


def nag_text(user: User) -> str:
    state = (
        t("nag_state_on", interval=user.nag_interval, count=user.nag_count)
        if user.nag_enabled else t("nag_state_off")
    )
    return f"{t('nag_about')}\n\n{state}"


@router.message(F.text.in_(BTN_SETTINGS))
@router.message(Command("settings"))
async def show_settings(message: Message, state: FSMContext, user: User) -> None:
    await state.clear()
    await message.answer(settings_text(user), reply_markup=settings_kb())


async def _send_voice_sample(message: Message, user: User) -> None:
    sample = await speak_task(t("voice_sample_title"), user.voice, user.language)
    if sample:
        try:
            await message.answer_voice(BufferedInputFile(sample, "namuna.mp3"), caption=t("voice_sample"))
        except TelegramBadRequest:  # foydalanuvchi ovozli xabarlarni taqiqlagan
            await message.answer(t("voice_forbidden"))


@router.callback_query(SettingsCb.filter())
async def open_section(
    call: CallbackQuery, callback_data: SettingsCb, state: FSMContext, session: AsyncSession, user: User
) -> None:
    if await state.get_state() == Settings.digest_time:  # vaqt yozmasdan boshqa tugmani bosdi
        await state.clear()

    match callback_data.section:
        case "lang":
            await safe_edit(call.message, t("row_lang", value=LANGUAGES[get_lang()]), lang_kb())
        case "alerts":
            await safe_edit(call.message, alerts_text(user), alerts_kb())
        case "digests":
            await safe_edit(call.message, digests_text(user), digests_kb())
        case "tz":
            await safe_edit(call.message, tz_text(user), timezone_kb(user.timezone))
        case "nag":
            await safe_edit(call.message, nag_text(user), nag_kb(user))
        case "voice":
            await safe_edit(call.message, voice_text(user), voice_kb(user))
        case "sound":
            await call.answer(t("sounds_sending"))
            for number, sound in enumerate(SOUNDS, start=1):
                key, name = (get_lang(), sound), t("sounds")[sound]
                sent = await call.message.answer_audio(
                    _sound_ids.get(key) or FSInputFile(ASSETS / f"{sound}.mp3", filename=f"{name}.mp3"),
                    title=name,
                    performer=t("sound_number", n=number),
                    disable_notification=True,
                )
                if sent.audio:
                    _sound_ids[key] = sent.audio.file_id
            await call.message.answer(t("sound_help"))
            await repo.set_sound_tips_left(session, user, 0)
            return  # tugmaga javob yuqorida berilgan
        case "voice_on":  # ish saqlangandan keyingi taklifdagi tugma
            await safe_edit(
                call.message,
                t("voice_choose"),
                voice_choice_kb(user.voice),
            )
        case "nosound":
            await repo.set_sound_tips_left(session, user, 0)
            await safe_edit(call.message, t("tip_declined"))
        case _:
            await safe_edit(call.message, settings_text(user), settings_kb())
    await call.answer()


@router.callback_query(LangCb.filter())
async def choose_language(
    call: CallbackQuery, callback_data: LangCb, bot: Bot, config: Config,
    session: AsyncSession, user: User,
) -> None:
    code = callback_data.code
    if code not in LANGUAGES:
        await call.answer(t("unknown_value"), show_alert=True)
        return

    changed = code != user.language
    await repo.set_language(session, user, code)
    set_lang(code)
    await safe_edit(
        call.message, t("row_lang", value=LANGUAGES[code]),
        lang_kb(start=callback_data.start, demo=callback_data.start)
    )
    await call.answer(t("saved"))
    if not changed:
        return

    # Pastki menyu faqat yangi xabar bilan almashadi
    text = start_text(call.from_user.first_name, user, config) if callback_data.start else t("lang_changed")
    await call.message.answer(text, reply_markup=main_menu())
    await set_chat_commands(bot, config, user.id, code)


@router.callback_query(TzCb.filter())
async def set_tz(call: CallbackQuery, callback_data: TzCb, session: AsyncSession, user: User) -> None:
    if callback_data.name not in TIMEZONES:
        await call.answer(t("unknown_value"), show_alert=True)
        return

    await repo.set_timezone(session, user, callback_data.name)
    await safe_edit(call.message, tz_text(user), timezone_kb(user.timezone))
    await call.answer(t("saved"))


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
        await call.answer(t("unknown_value"), show_alert=True)
        return

    await safe_edit(call.message, nag_text(user), nag_kb(user))
    await call.answer(t("saved"))


@router.callback_query(VoiceCb.filter())
async def set_voice(call: CallbackQuery, callback_data: VoiceCb, session: AsyncSession, user: User) -> None:
    name = callback_data.name
    if name != "off" and name not in VOICES:
        await call.answer(t("unknown_value"), show_alert=True)
        return

    await repo.set_voice(session, user, "" if name == "off" else name)
    if callback_data.tip and user.voice:
        await repo.set_sound_tips_left(session, user, 0)
        await safe_edit(
            call.message,
            t("voice_enabled", voice=_voice_label(user)),
            voice_choice_kb(user.voice),
        )
    else:
        await safe_edit(call.message, voice_text(user), voice_kb(user))
    await call.answer(t("saved"))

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
            t("digest_type", example=example),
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
        await call.answer(t("unknown_value"), show_alert=True)
        return
    await repo.set_digest_time(session, user, kind, hour)
    await safe_edit(call.message, digest_settings_text(user, kind), digest_settings_kb(kind, hour, 0))
    await call.answer(t("saved"))


@router.message(
    Settings.digest_time, F.text, ~F.text.startswith("/"), ~F.text.in_(BTN_NEW | BTN_TASKS | BTN_TODAY)
)
async def typed_digest_time(message: Message, state: FSMContext, session: AsyncSession, user: User) -> None:
    kind = (await state.get_data())["kind"]
    parsed = parse_time(message.text)
    if parsed is None:
        await message.answer(
            t("digest_not_understood"), reply_markup=digest_time_kb(kind)
        )
        return
    await state.clear()
    await repo.set_digest_time(session, user, kind, *parsed)
    await message.answer(
        f"{t('task_saved')}\n\n{digest_settings_text(user, kind)}",
        reply_markup=digest_settings_kb(kind, *parsed),
    )
