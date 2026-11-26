from aiogram.fsm.state import State, StatesGroup


class NewTask(StatesGroup):
    title = State()    # ish nomi
    date = State()     # sana
    time = State()     # soat
    offsets = State()  # qachon eslatish
