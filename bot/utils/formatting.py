"""Foydalanuvchiga yuboriladigan matnlar."""

from html import escape

from bot.db.models import Reminder, Task
from bot.utils.timeutils import fmt_dt, human_offset, to_local, utcnow


def reminder_label(offset: int | None) -> str:
    if offset is None:
        return "qayta eslatma"
    if offset == 0:
        return "aynan vaqtida"
    return f"{human_offset(offset)} oldin"


def task_card_text(task: Task, tz: str) -> str:
    due = to_local(task.due_at, tz)
    mark = "⚠️ <i>Vaqti o'tgan</i>\n" if task.due_at <= utcnow() else ""
    lines = [f"📌 <b>{escape(task.title)}</b>", f"🕑 {fmt_dt(due)}", mark]

    pending = [r for r in task.reminders if not r.sent]
    if pending:
        lines.append("🔔 <b>Eslatmalar:</b>")
        for r in pending:
            lines.append(f"   • {fmt_dt(to_local(r.remind_at, tz))} — {reminder_label(r.offset_minutes)}")
    return "\n".join(lines).strip()


def reminder_message_text(reminder: Reminder, tz: str) -> str:
    task = reminder.task
    body = f"📌 <b>{escape(task.title)}</b>\n🕑 {fmt_dt(to_local(task.due_at, tz))}"

    if reminder.offset_minutes is None:
        return f"🔁 <b>Eslatma</b>\n\n{body}"
    if reminder.offset_minutes == 0:
        return f"⏰ <b>Vaqti keldi!</b>\n\n{body}\n\nBajardingizmi?"
    return f"🔔 <b>{human_offset(reminder.offset_minutes)} qoldi</b>\n\n{body}"
