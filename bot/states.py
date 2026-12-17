from aiogram.fsm.state import State, StatesGroup


class NewTask(StatesGroup):
    title = State()    # ish nomi
    date = State()     # sana
    time = State()     # soat
    offsets = State()  # qachon eslatish


class EditTask(StatesGroup):
    title = State()    # yangi nom kutilmoqda
    # Sana/vaqt va eslatmalar NewTask qadamlari orqali o'zgartiriladi (state'da edit_task_id bo'ladi)


class Settings(StatesGroup):
    digest_time = State()  # ertalabki xulosa vaqti yozilishi kutilmoqda
