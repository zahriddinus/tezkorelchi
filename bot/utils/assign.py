"""Guruhda ishni aniq odamga topshirish: "/new @Vali Hisobot juma 17:00"."""

import re
from html import escape

from aiogram.types import User as TgUser

from bot.db.models import Task

# Telegram username: 5-32 belgi, harf bilan boshlanadi
USERNAME_RE = re.compile(r"(?<![\w@])@([A-Za-z][A-Za-z0-9_]{4,31})\b")


def extract_username(text: str, bot_username: str | None) -> tuple[str, str | None]:
    """Matndan birinchi @username ni ajratadi (botning o'zinikidan tashqari)."""
    for match in USERNAME_RE.finditer(text):
        name = match[1]
        if bot_username and name.lower() == bot_username.lower():
            continue
        rest = (text[:match.start()] + text[match.end():]).strip()
        return " ".join(rest.split()), name
    return text, None


def person(user: TgUser) -> dict:
    return {"id": user.id, "username": user.username, "name": user.full_name}


def is_assigned(task: Task) -> bool:
    return bool(task.assignee_id or task.assignee_username)


def mention(task: Task) -> str:
    """Xabarda belgilash (u odamga bildirishnoma boradi)."""
    if task.assignee_username:
        return f"@{task.assignee_username}"
    return f'<a href="tg://user?id={task.assignee_id}">{escape(task.assignee_name or "?")}</a>'


def plain_name(task: Task) -> str:
    """Belgilamasdan, faqat ism (ro'yxatlarda har safar bildirishnoma ketmasin)."""
    return task.assignee_name or task.assignee_username or "?"


def can_manage(task: Task, user: TgUser) -> bool:
    """Topshirilgan ishni faqat o'sha odam yoki topshirgan odam yopa/o'zgartira oladi."""
    if not is_assigned(task):
        return True
    if user.id in (task.assignee_id, task.creator_id):
        return True
    return bool(task.assignee_username and user.username and task.assignee_username.lower() == user.username.lower())
