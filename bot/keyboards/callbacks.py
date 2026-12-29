"""Inline tugmalar uchun callback ma'lumotlari."""

from aiogram.filters.callback_data import CallbackData

# Oddiy (parametrsiz) callback'lar
CANCEL = "cancel"
NOOP = "noop"
OFFSETS_SAVE = "offsets_save"
NAG_TOGGLE = "nag_toggle"    # ish qo'shishda "takrorla" tugmasi
TIME_MANUAL = "time_manual"  # "O'zim kiritaman" tugmasi
TRY_DEMO = "try_demo"        # /start: namuna eslatma
TIME_BACK = "time_back"      # qo'lda kiritishdan tayyor vaqtlarga qaytish


class DateCb(CallbackData, prefix="date"):
    value: str  # today | tomorrow | after | calendar


class CalCb(CallbackData, prefix="cal"):
    action: str  # nav | day | back
    year: int = 0
    month: int = 0
    day: int = 0


class TimeCb(CallbackData, prefix="time"):
    hour: int
    minute: int


class OffsetCb(CallbackData, prefix="off"):
    minutes: int


class TaskCb(CallbackData, prefix="task"):
    action: str  # view | done | delete | restore | snooze | snooze60 | snooze1440 | ack | share
    task_id: int


class DoneCb(CallbackData, prefix="rdone"):
    """Takrorlanuvchi ishda "Bajarildi": eski xabardagi tugma keyingi safarni yopib qo'ymasligi uchun."""

    task_id: int
    due: int  # qaysi safar ekani (UTC, epoch soniya), 0 = oldingi safarning "keyinroq" eslatmasi


class RepeatCb(CallbackData, prefix="rep"):
    value: str  # menu | back | once | daily | work | weekly | monthly


class EditCb(CallbackData, prefix="edit"):
    field: str  # menu | title | when | offsets
    task_id: int


class PageCb(CallbackData, prefix="page"):
    page: int


class TodayPageCb(CallbackData, prefix="today"):
    page: int


class SettingsCb(CallbackData, prefix="set"):
    section: str  # main | lang | tz | alerts | digests | nag | sound | nosound | voice | voice_on (taklifdan)


class LangCb(CallbackData, prefix="lang"):
    code: str
    start: bool = False  # /start ostidagi tanlov: tanlangach salomlashuv shu tilda qayta yuboriladi


class NagCb(CallbackData, prefix="nag"):
    field: str  # enabled | interval | count
    value: int


class DigestMenuCb(CallbackData, prefix="dgm"):
    kind: str  # morning | evening
    typing: bool = False  # "O'zim kiritaman"


class DigestCb(CallbackData, prefix="dgs"):
    kind: str
    hour: int  # -1 = o'chirish


class VoiceCb(CallbackData, prefix="voice"):
    name: str  # off yoki services/tts.py dagi kalit
    tip: bool = False  # ish saqlangandan keyingi taklifdan bosilgan


class TzCb(CallbackData, prefix="tz"):
    name: str
