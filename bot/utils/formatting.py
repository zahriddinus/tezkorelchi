"""Foydalanuvchiga yuboriladigan matnlar."""

from html import escape

from bot.db.models import Reminder, Task
from bot.i18n import t
from bot.utils import recurrence
from bot.utils.assign import is_assigned, mention
from bot.utils.timeutils import fmt_dt, human_offset, to_local, utcnow


def reminder_label(offset: int | None, attempt: int = 0) -> str:
    if attempt > 0:
        return t("label_repeat")
    if offset is None:
        return t("label_snooze")
    if offset == 0:
        return t("label_exact")
    return t("label_before", offset=human_offset(offset))


def task_card_text(task: Task, tz: str) -> str:
    due = to_local(task.due_at, tz)
    mark = t("overdue_mark") + "\n" if task.due_at <= utcnow() else ""
    lines = [f"📌 <b>{escape(task.title)}</b>", f"🕑 {fmt_dt(due)}"]
    if task.recurrence:
        lines.append(f"🔄 {recurrence.label(task.recurrence)}")
    if is_assigned(task):
        lines.append(t("assignee_line", who=mention(task)))
    lines.append(mark)

    pending = [r for r in task.reminders if not r.sent]
    if pending:
        lines.append(t("card_reminders"))
        for r in pending:
            lines.append(f"   • {fmt_dt(to_local(r.remind_at, tz))} — {reminder_label(r.offset_minutes, r.attempt)}")
        if task.nag and task.user.nag_enabled and any(not r.offset_minutes for r in pending):
            lines.append(t("card_nag"))
    return "\n".join(lines).strip()


def reminder_message_text(reminder: Reminder, tz: str, is_last: bool = False) -> str:
    """is_last: qat'iy rejimdagi oxirgi takror."""
    task = reminder.task
    body = f"📌 <b>{escape(task.title)}</b>\n🕑 {fmt_dt(to_local(task.due_at, tz))}"

    if task.recurrence:
        body += f"\n🔄 {recurrence.label(task.recurrence)}"
    if is_assigned(task):
        body += "\n" + t("assignee_line", who=mention(task))

    if reminder.attempt > 0:
        header = t("remind_last") if is_last else t("remind_again", n=reminder.attempt + 1)
    elif reminder.offset_minutes is None:
        return f"{t('remind_snoozed')}\n\n{body}"
    elif reminder.offset_minutes == 0:
        header = t("remind_now")
    else:
        return f"{t('remind_before', offset=human_offset(reminder.offset_minutes))}\n\n{body}"
    return f"{header}\n\n{body}\n\n{t('remind_question')}"
