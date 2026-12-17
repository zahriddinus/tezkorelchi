"""Ruscha va inglizcha gaplar. O'zbekchasi: test_parser.py."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from bot.services.parser import BadDateError, parse_task, parse_time, parse_when

NOW = datetime(2026, 12, 17, 15, 30, tzinfo=ZoneInfo("Asia/Tashkent"))  # payshanba

# (gap, ish nomi, takrorlanish, vaqtlar)
RU = [
    ("К врачу завтра в 14:30", "К врачу", "", "18.12 14:30"),
    ("Завтра в 10:00 встреча", "Встреча", "", "18.12 10:00"),
    ("Совещание в понедельник в 3 часа", "Совещание", "", "21.12 15:00"),
    ("Встреча во вторник в 10 часов", "Встреча", "", "22.12 10:00"),
    ("В пятницу в 18:00 ужин с друзьями", "Ужин с друзьями", "", "18.12 18:00"),
    ("Отчёт к пятнице 17:00", "Отчёт", "", "18.12 17:00"),
    ("Тренировка в сб в 9:00", "Тренировка", "", "19.12 09:00"),
    ("Встреча в следующую среду в 11:00", "Встреча", "", "23.12 11:00"),
    ("Отпуск на следующей неделе в 9:00", "Отпуск", "", "24.12 09:00"),
    ("Послезавтра в 8 утра сдать анализы", "Сдать анализы", "", "19.12 08:00"),
    ("День рождения 25 декабря 10:00", "День рождения", "", "25.12 10:00"),
    ("День рождения мамы 8 марта в 10:00", "День рождения мамы", "", "08.03 10:00"),
    ("Оплата 25-го декабря в 10:00", "Оплата", "", "25.12 10:00"),
    ("Оплата 25 декабря 2026 года в 10:00", "Оплата", "", "25.12 10:00"),
    ("Оплата 20 числа в 10:00", "Оплата", "", "20.12 10:00"),
    ("Встреча 28.12 в 10:00", "Встреча", "", "28.12 10:00"),
    ("Позвонить маме в 8 вечера", "Позвонить маме", "", "17.12 20:00"),
    ("Обед завтра в час дня", "Обед", "", "18.12 13:00"),
    ("Обед завтра в 2 часа дня", "Обед", "", "18.12 14:00"),
    ("Обед завтра в полдень", "Обед", "", "18.12 12:00"),
    ("Рейс завтра в 3 часа ночи", "Рейс", "", "18.12 03:00"),
    ("Завтра в 3 к врачу", "К врачу", "", "18.12 15:00"),
    ("Встреча завтра в 5", "Встреча", "", "18.12 17:00"),
    ("Завтра утром в 7 пробежка", "Пробежка", "", "18.12 07:00"),
    ("Сегодня вечером в 9 фильм", "Фильм", "", "17.12 21:00"),
    ("Выпить чай через 30 минут", "Выпить чай", "", "17.12 16:00"),
    ("Через час позвонить врачу", "Позвонить врачу", "", "17.12 16:30"),
    ("Через полчаса выключить духовку", "Выключить духовку", "", "17.12 16:00"),
    ("Через полтора часа выйти", "Выйти", "", "17.12 17:00"),
    ("Выйти через 1 час 20 минут", "Выйти", "", "17.12 16:50"),
    ("Через 3 дня в 10:00 анализы", "Анализы", "", "20.12 10:00"),
    ("Напомни мне завтра в 9:00 купить хлеб", "Купить хлеб", "", "18.12 09:00"),
    ("Напомни через 10 минут проверить суп", "Проверить суп", "", "17.12 15:40"),
    ("Лекарство завтра в 8:00 и 20:00", "Лекарство", "", "18.12 08:00, 18.12 20:00"),
    ("Лекарство завтра в 8 утра и 8 вечера", "Лекарство", "", "18.12 08:00, 18.12 20:00"),
    ("Совещание завтра с 10:00 до 12:00", "Совещание с 10:00 до 12:00", "", "18.12 10:00"),
    ("Таблетка завтра в 9 и в 21", "Таблетка", "", "18.12 09:00, 18.12 21:00"),
    ("Поздравить Олю с днём рождения 5 мая 10:00", "Поздравить Олю с днём рождения", "", "05.05 10:00"),
    ("Через 2 недели в понедельник в 9:00 отчёт", "Отчёт", "", "28.12 09:00"),
    ("Снять квартиру на 3 дня 18:00", "Снять квартиру на 3 дня", "", "17.12 18:00"),
    ("Составить план дня 18:00", "Составить план дня", "", "17.12 18:00"),
    ("Купить 2 кг мяса 18:00", "Купить 2 кг мяса", "", "17.12 18:00"),
    # takrorlanish
    ("Принять лекарство каждый день в 21:00", "Принять лекарство", "daily", "17.12 21:00"),
    ("Зарядка ежедневно в 7:00", "Зарядка", "daily", "18.12 07:00"),
    ("Каждое утро в 8 зарядка", "Зарядка", "daily", "18.12 08:00"),
    ("Каждый вечер в 9 читать книгу", "Читать книгу", "daily", "17.12 21:00"),
    ("Английский по понедельникам в 18:00", "Английский", "weekly:0", "21.12 18:00"),
    ("Английский по понедельникам и пятницам в 18:00", "Английский", "weekly:0,4", "18.12 18:00"),
    ("Бассейн каждую среду 19:00", "Бассейн", "weekly:2", "23.12 19:00"),
    ("Планёрка по будням в 9:00", "Планёрка", "weekly:0,1,2,3,4", "18.12 09:00"),
    ("Уборка по выходным в 11:00", "Уборка", "weekly:5,6", "19.12 11:00"),
    ("Оплата квартиры каждый месяц 5 числа 10:00", "Оплата квартиры", "monthly:5", "05.01 10:00"),
    ("Оплата 5 числа каждого месяца в 10:00", "Оплата", "monthly:5", "05.01 10:00"),
    ("Отчёт каждого 20 числа в 10:00", "Отчёт", "monthly:20", "20.12 10:00"),
]

EN = [
    ("See the doctor tomorrow at 14:30", "See the doctor", "", "18.12 14:30"),
    ("Tomorrow at 10:00 meeting", "Meeting", "", "18.12 10:00"),
    ("Meeting on Monday at 3 pm", "Meeting", "", "21.12 15:00"),
    ("Meeting Monday 10am", "Meeting", "", "21.12 10:00"),
    ("Dinner with John on Friday at 7:30pm", "Dinner with John", "", "18.12 19:30"),
    ("Gym on Sat at 9:00", "Gym", "", "19.12 09:00"),
    ("Meeting next Wednesday at 11:00", "Meeting", "", "23.12 11:00"),
    ("Report next week at 9 a.m.", "Report", "", "24.12 09:00"),
    ("Birthday December 25 10:00", "Birthday", "", "25.12 10:00"),
    ("Birthday on 25 December at 10:00", "Birthday", "", "25.12 10:00"),
    ("Birthday on the 25th of December at 10:00", "Birthday", "", "25.12 10:00"),
    ("Birthday Dec 25th, 2026 at 10 am", "Birthday", "", "25.12 10:00"),
    ("Rent on the 20th at 10:00", "Rent", "", "20.12 10:00"),
    ("Meeting 28.12 10 am", "Meeting", "", "28.12 10:00"),
    ("Meeting 12/25 10am", "Meeting", "", "25.12 10:00"),
    ("Call mom at 5", "Call mom", "", "17.12 17:00"),
    ("Call mom at 8 in the evening", "Call mom", "", "17.12 20:00"),
    ("Tomorrow at 3 with John", "With John", "", "18.12 15:00"),
    ("Lunch tomorrow at noon", "Lunch", "", "18.12 12:00"),
    ("Flight tomorrow at 12 am", "Flight", "", "18.12 00:00"),
    ("Lunch tomorrow at 12 pm", "Lunch", "", "18.12 12:00"),
    ("Movie tonight at 9", "Movie", "", "17.12 21:00"),
    ("Run tomorrow morning at 6", "Run", "", "18.12 06:00"),
    ("Drink tea in 30 minutes", "Drink tea", "", "17.12 16:00"),
    ("In an hour call the bank", "Call the bank", "", "17.12 16:30"),
    ("Turn off the oven in half an hour", "Turn off the oven", "", "17.12 16:00"),
    ("Leave in an hour and a half", "Leave", "", "17.12 17:00"),
    ("Leave in 1 hour 20 minutes", "Leave", "", "17.12 16:50"),
    ("Tests in 3 days at 10:00", "Tests", "", "20.12 10:00"),
    ("Remind me to buy bread tomorrow at 9 am", "Buy bread", "", "18.12 09:00"),
    ("Remind me in 10 minutes to check the soup", "Check the soup", "", "17.12 15:40"),
    ("Remind me tomorrow at 5 pm to call mom", "Call mom", "", "18.12 17:00"),
    ("Medicine tomorrow at 8 am and 8 pm", "Medicine", "", "18.12 08:00, 18.12 20:00"),
    ("Medicine tomorrow at 8:00 and 20:00", "Medicine", "", "18.12 08:00, 18.12 20:00"),
    ("Meeting tomorrow 3-5 pm", "Meeting 3-5 pm", "", "18.12 15:00"),
    ("Meeting tomorrow 10-12 pm", "Meeting 10-12 pm", "", "18.12 10:00"),
    ("Meeting tomorrow from 10:00 to 12:00", "Meeting from 10:00 to 12:00", "", "18.12 10:00"),
    ("Meeting on the 5th floor 18:00", "Meeting on the 5th floor", "", "17.12 18:00"),
    ("Morning run 18:00", "Morning run", "", "17.12 18:00"),
    ("Finish homework to do 18:00", "Finish homework to do", "", "17.12 18:00"),
    # takrorlanish
    ("Take medicine every day at 21:00", "Take medicine", "daily", "17.12 21:00"),
    ("Workout daily at 7 am", "Workout", "daily", "18.12 07:00"),
    ("Daily report 18:00", "Daily report", "", "17.12 18:00"),
    ("Every evening at 9 read a book", "Read a book", "daily", "17.12 21:00"),
    ("English class every Monday 18:00", "English class", "weekly:0", "21.12 18:00"),
    ("English class every Monday and Friday at 6 pm", "English class", "weekly:0,4", "18.12 18:00"),
    ("Yoga on Tuesdays and Sundays at 19:00", "Yoga", "weekly:1,6", "20.12 19:00"),
    ("Yoga every Tue, Thu 19:00", "Yoga", "weekly:1,3", "17.12 19:00"),
    ("Standup on weekdays at 9:00", "Standup", "weekly:0,1,2,3,4", "18.12 09:00"),
    ("Cleaning every weekend at 11:00", "Cleaning", "weekly:5,6", "19.12 11:00"),
    ("Pay the rent every month on the 5th 10:00", "Pay the rent", "monthly:5", "05.01 10:00"),
    ("Pay the rent on the 5th of every month at 10:00", "Pay the rent", "monthly:5", "05.01 10:00"),
]


def fmt(dues: list[datetime]) -> str:
    return ", ".join(f"{d:%d.%m %H:%M}" for d in dues)


@pytest.mark.parametrize(
    ("lang", "text", "title", "rule", "dues"),
    [("ru", *case) for case in RU] + [("en", *case) for case in EN],
    ids=[case[0] for case in RU + EN],
)
def test_sentence(lang, text, title, rule, dues):
    task = parse_task(text, NOW, lang)
    assert (task.title, task.repeat, fmt(task.dues)) == (title, rule, dues)


@pytest.mark.parametrize(("text", "title", "day"), [
    ("Встреча завтра", "Встреча", "18.12"),
    ("Встреча в понедельник", "Встреча", "21.12"),
    ("Собрание завтра в 5 классе", "Собрание в 5 классе", "18.12"),
    ("Meeting tomorrow", "Meeting", "18.12"),
    ("Meeting on Monday morning", "Meeting", "21.12"),
    ("Meet at 5 Main street tomorrow", "Meet at 5 Main street", "18.12"),
])
def test_day_without_time(text, title, day):
    task = parse_task(text, NOW, "ru")
    assert (task.title, task.dues, f"{task.day:%d.%m}") == (title, [], day)


@pytest.mark.parametrize(("text", "title"), [
    ("Купить хлеб", "Купить хлеб"), ("План дня", "План дня"), ("Спать 8 часов", "Спать 8 часов"),
    ("Отчёт за январь", "Отчёт за январь"), ("Утренняя пробежка", "Утренняя пробежка"),
    ("Напомни купить хлеб", "купить хлеб"),
    ("Buy bread", "Buy bread"), ("Morning run", "Morning run"), ("Daily report", "Daily report"),
    ("Sat exam papers", "Sat exam papers"), ("Read 10 pages", "Read 10 pages"), ("Things to do", "Things to do"),
    ("Remind me to buy bread", "Buy bread"),
])
def test_plain_title(text, title):
    task = parse_task(text, NOW, "en")
    assert (task.title.lower(), task.dues, task.day, task.repeat) == (title.lower(), [], None, "")


def test_marta_depends_on_language():
    """"3 marta" o'zbekcha necha marta, ruscha esa sana."""
    uz = parse_task("Dori ichish 3 marta 18:00", NOW, "uz")
    assert (uz.title, fmt(uz.dues)) == ("Dori ichish 3 marta", "17.12 18:00")
    assert fmt(parse_task("Подарок 8 марта 18:00", NOW, "ru").dues) == "08.03 18:00"


@pytest.mark.parametrize("text", [
    "Встреча 31 февраля 10:00", "Встреча завтра в понедельник 10:00", "Meeting February 31 10:00",
    "Meeting on Monday or Friday 10:00",
])
def test_bad_date(text):
    with pytest.raises(BadDateError):
        parse_task(text, NOW, "ru")


@pytest.mark.parametrize(("text", "expected"), [
    ("в 14:30", (14, 30)), ("в 3 часа", (15, 0)), ("8 вечера", (20, 0)), ("в 9 утра", (9, 0)), ("в 18", (18, 0)),
    ("at 14:30", (14, 30)), ("3 pm", (15, 0)), ("3:45pm", (15, 45)), ("9 a.m.", (9, 0)), ("at 10 o'clock", (10, 0)),
    ("noon pizza", None), ("встреча", None),
])
def test_parse_time(text, expected):
    assert parse_time(text) == expected


@pytest.mark.parametrize(("text", "expected"), [
    ("завтра", "18.12"), ("в понедельник", "21.12"), ("25 декабря", "25.12"), ("завтра в 14:30", "18.12 14:30"),
    ("tomorrow", "18.12"), ("on Monday", "21.12"), ("December 25", "25.12"), ("tomorrow at 3 pm", "18.12 15:00"),
    ("не знаю", None), ("tomorrow meeting", None),
])
def test_parse_when(text, expected):
    when = parse_when(text, NOW, "ru")
    result = when and (fmt(when.dues) or f"{when.day:%d.%m}")
    assert result == expected
