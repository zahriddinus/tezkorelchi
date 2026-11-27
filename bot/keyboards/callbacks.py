"""Inline tugmalar uchun callback ma'lumotlari."""

from aiogram.filters.callback_data import CallbackData

# Oddiy (parametrsiz) callback'lar
CANCEL = "cancel"
NOOP = "noop"
OFFSETS_SAVE = "offsets_save"
TIME_MANUAL = "time_manual"  # "O'zim kiritaman" tugmasi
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
    action: str  # view | done | delete | snooze
    task_id: int


class EditCb(CallbackData, prefix="edit"):
    field: str  # menu | title | when | offsets
    task_id: int


class PageCb(CallbackData, prefix="page"):
    page: int


class TzCb(CallbackData, prefix="tz"):
    name: str
