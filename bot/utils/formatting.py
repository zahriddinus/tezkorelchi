"""Foydalanuvchiga yuboriladigan matnlar."""

from html import escape

from bot.db.models import Reminder, Task
from bot.utils import recurrence
from bot.utils.timeutils import fmt_dt, human_offset, to_local, utcnow


def reminder_label(offset: int | None, attempt: int = 0) -> str:
    if attempt > 0:
        return "takroriy eslatma"
    if offset is None:
        return "qayta eslatma"
    if offset == 0:
        return "aynan vaqtida"
    return f"{human_offset(offset)} oldin"


def task_card_text(task: Task, tz: str) -> str:
    due = to_local(task.due_at, tz)
    mark = "⚠️ <i>Vaqti o'tgan</i>\n" if task.due_at <= utcnow() else ""
    lines = [f"📌 <b>{escape(task.title)}</b>", f"🕑 {fmt_dt(due)}", mark]
    if task.recurrence:
        lines.insert(2, f"🔄 {recurrence.label(task.recurrence)}")

    pending = [r for r in task.reminders if not r.sent]
    if pending:
        lines.append("🔔 <b>Eslatmalar:</b>")
        for r in pending:
            lines.append(f"   • {fmt_dt(to_local(r.remind_at, tz))} — {reminder_label(r.offset_minutes, r.attempt)}")
        if task.nag and task.user.nag_enabled and any(not r.offset_minutes for r in pending):
            lines.append("🔁 <i>Javob bermaguningizcha takrorlayman</i>")
    return "\n".join(lines).strip()


def reminder_message_text(reminder: Reminder, tz: str, is_last: bool = False) -> str:
    """is_last: qat'iy rejimdagi oxirgi takror."""
    task = reminder.task
    body = f"📌 <b>{escape(task.title)}</b>\n🕑 {fmt_dt(to_local(task.due_at, tz))}"

    if task.recurrence:
        body += f"\n🔄 {recurrence.label(task.recurrence)}"

    if reminder.attempt > 0:
        if is_last:
            return f"🚨 <b>Oxirgi eslatma!</b>\n\n{body}\n\nBajardingizmi?"
        return f"🔔 <b>{reminder.attempt + 1}-eslatma</b> (javobingizni kutyapman)\n\n{body}\n\nBajardingizmi?"
    if reminder.offset_minutes is None:
        return f"🔁 <b>Eslatma</b>\n\n{body}"
    if reminder.offset_minutes == 0:
        return f"⏰ <b>Vaqti keldi!</b>\n\n{body}\n\nBajardingizmi?"
    return f"🔔 <b>{human_offset(reminder.offset_minutes)} qoldi</b>\n\n{body}"
