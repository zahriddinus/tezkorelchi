"""Inglizcha matnlar."""

TEXTS = {
    # ---------- Sana va vaqt ----------
    "months": ["January", "February", "March", "April", "May", "June",
               "July", "August", "September", "October", "November", "December"],
    "months_title": ["January", "February", "March", "April", "May", "June",
                     "July", "August", "September", "October", "November", "December"],
    "weekdays_short": ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"],
    "today": "Today",
    "tomorrow": "Tomorrow",
    "after_tomorrow": "In 2 days",
    "date": "{day} {month}",
    "days": ("{n} day", "{n} days"),
    "hours": ("{n} hour", "{n} hours"),
    "minutes": ("{n} minute", "{n} minutes"),

    # ---------- Takrorlanish ----------
    "repeat_once": "Once",
    "repeat_daily": "Every day",
    "repeat_workdays": "Weekdays (Mon–Fri)",
    "repeat_weekly": "Every {days}",
    "repeat_weekdays": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "repeat_monthly": "Every month on day {day}",

    # ---------- Pastki menyu ----------
    "menu_new": "➕ New task",
    "menu_tasks": "📋 My tasks",
    "menu_today": "📅 Today",
    "menu_settings": "⚙️ Settings",
    "menu_placeholder": "Example: See the doctor tomorrow at 14:30",

    # ---------- Boshlash va yordam ----------
    "start": (
        "👋 Hello, <b>{name}</b>!\n\n"
        "I remind you about your tasks ⏰\n"
        "Write what you need to do and when. "
        "I'll message you when the time comes.\n\n"
        "🌍 Your time zone: {tz} (you can change it in ⚙️ Settings)"
    ),
    "privacy": (
        "🔒 <i>Your tasks are stored only to send you reminders and are not shown to strangers. "
        "Data goes to an outside service in only two cases: 🎤 Google turns your voice message into text "
        "(it may use the recording to improve its services), "
        "🗣 if you turn on reading aloud yourself, Microsoft turns the task name into speech.</i>"
    ),
    "help": (
        "📖 <b>How does it work?</b>\n\n"
        "<b>Option 1 (easy):</b> press ➕ <b>New task</b> "
        "and the bot will ask for the details.\n\n"
        "<b>Option 2 (fast):</b> write it in one message:\n"
        "• <code>See the doctor tomorrow at 14:30</code>\n"
        "• <code>Meeting on Monday at 3 pm</code>\n"
        "• <code>Birthday December 25 10:00</code>\n"
        "• <code>Drink tea in 30 minutes</code>\n"
        "• <code>Take medicine every day at 21:00</code>\n"
        "• <code>English class every Monday 18:00</code>\n"
        "• <code>Pay the rent every month on the 5th 10:00</code>\n\n"
        "Then choose when to be reminded. By default I remind you 2 hours, 1 hour "
        "and 15 minutes before, and at the exact time.\n\n"
        "🔁 If you don't respond, I'll remind you a few more times. "
        "You can change this or turn it off in ⚙️ Settings.\n\n"
        "↩️ Reply to a reminder with a new time (for example, <code>tomorrow at 9:00</code>) to move the task.\n\n"
        "☀️ Every day at 07:00 I send yesterday's unfinished tasks and today's tasks, and 🌙 at 21:00 the results "
        "of the day and the plan for tomorrow (you can change the times in Settings).\n\n"
        "<b>Commands:</b>\n"
        "/new — new task\n"
        "/tasks — my tasks\n"
        "/today — today's tasks\n"
        "/settings — language, time zone, sounds, repeats, summaries\n"
        "/feedback — suggestions or problems\n"
        "/share — share the bot with friends\n"
        "/cancel — cancel"
    ),
    "cancelled": "❌ Cancelled.\n\n✍️ Type a new task below or send a voice message.",
    "stale_button": (
        "⌛ This button is out of date (the bot may have been updated).\n\n"
        "Please start again: ➕ New task or 📋 My tasks."
    ),

    # ---------- Ovozli va boshqa xabarlar ----------
    "voice_note": "🎤 You can send a voice message instead of typing. <i>A Google service turns it into text.</i>",
    "voice_heard": "🎤 I heard: <i>{text}</i>",
    "voice_unsupported": "🎤 I can't understand voice messages yet. Please type it instead.\nFor example: <code>Meeting tomorrow at 10:00</code>",
    "btn_voice_retry": "🔄 Say it again",
    "btn_voice_fix": "✏️ Fix the text",
    "voice_retry": "🎙 OK, say it again or type it.",
    "voice_retry_late": "This voice message has already been used. Please send a new one.",
    "voice_too_long": "🎤 The voice message is too long. Please keep it under {limit} seconds.",
    "voice_day_limit": "🎤 You've used up today's voice messages ({limit} per day). You can speak again tomorrow, for now please type it.",
    "voice_failed": "🎤 I couldn't turn the voice into text right now. Try again a bit later or type it.",
    "voice_empty": "🎤 I couldn't hear anything. Speak closer to the phone or type it.",
    "only_text": "🤔 I understand text. Write what you need to do and when.\nFor example: <code>Meeting tomorrow at 10:00</code>",
    "unknown_command": "🤔 There is no such command. All commands: /help",

    # ---------- Umumiy tugma va javoblar ----------
    "btn_cancel": "❌ Cancel",
    "btn_back": "⬅️ Back",
    "btn_type_time": "⌨️ Type my own",
    "btn_off": "🔕 Off",
    "btn_not_needed": "No, thanks",
    "saved": "✅ Saved",
    "state_off": "off",
    "unknown_value": "Unknown value",

    # ---------- Yangi ish ----------
    "ask_title": (
        "📝 <b>What do you need to do?</b>\nWrite the name of the task.\n\n"
        "💡 You can write everything at once: <code>See the doctor tomorrow at 14:30</code>"
    ),
    "ask_date": "📅 <b>When?</b>\nChoose or type a date (for example <code>28.11</code>).",
    "btn_other_date": "📅 Another date",
    "ask_time": (
        "🕑 <b>What time?</b>\n"
        "Choose one or type your own (for example <code>14:30</code>)."
    ),
    "btn_other_time": "⌨️ Type another time",
    "type_time": (
        "⌨️ <b>Type the time:</b>\n"
        "For example: <code>14:30</code>, <code>9:15</code> or just <code>18</code>"
    ),
    "offsets_hint": "🔔 <b>When should I remind you?</b> I'll remind you at the times marked ✅, tap to turn off the ones you don't need.",
    "nag_hint": (
        "🔁 If you don't respond on time, I'll remind you every {interval} min, up to {count} more times."
    ),
    "ask_repeat": "🔄 <b>How should it repeat?</b>",
    "btn_offset_exact": "At the exact time",
    "btn_offset_before": "{offset} before",
    "btn_nag": "🔁 Repeat until I respond",
    "btn_repeat": "🔄 Repeat: {rule}",
    "btn_save": "💾 Save",
    "use_buttons": "👆 Please choose one of the buttons above.",
    "date_not_understood": (
        "🤔 I didn't understand the date. For example: <code>28.11</code>, <code>tomorrow</code> "
        "or <code>Monday</code>"
    ),
    "time_not_understood": (
        "🤔 I didn't understand the time. For example: <code>14:30</code>, <code>9:15</code> or <code>18</code>"
    ),
    "bad_date": (
        "🤔 I didn't understand the date: there is no such day, or there are several dates.\n"
        "Write one exact date. For example: <code>Meeting December 25 10:00</code>"
    ),
    "date_passed": "⏳ This date has already passed. Enter another one.",
    "time_passed": "⏳ This time has already passed. Enter another one.",
    "date_passed_alert": "This date has already passed",
    "time_passed_alert": "This time has already passed",
    "title_missing": (
        "📝 Please write the task name too. For example: <code>Take medicine every day at 21:00</code>"
    ),
    "too_long": "✂️ Too long. Please use fewer than {limit} characters.",
    "expired_while_adding": "⏳ The time has passed. Please add the task again.",
    "pick_offset_alert": "Choose at least one reminder",
    "task_saved": "✅ <b>Saved!</b>",
    "tasks_saved": "✅ <b>{n} tasks saved!</b>",
    "task_changed": "✏️ <b>Changed!</b>",

    # ---------- Saqlangandan keyingi taklif ----------
    "tip_start": "💡 <b>Optional:</b> would you like stronger reminders?",
    "tip_voice": (
        "🗣 I can read the task name aloud when the time comes "
        "<i>(a Microsoft service creates the voice, so the task name is sent there)</i>."
    ),
    "tip_sound": (
        "🔊 Reminders can arrive with an alarm melody.\n\n"
        "Even if you choose nothing, I'll remind you on time."
    ),
    "btn_tip_voice": "🗣 Read the task aloud",
    "btn_tip_sound": "🔊 Set an alarm melody",
    "tip_declined": "👌 All right. If you need them later: <b>⚙️ Settings → 🔔 Reminders</b>.",

    # ---------- Ish kartasi va ro'yxatlar ----------
    "overdue_mark": "⚠️ <i>Overdue</i>",
    "card_reminders": "🔔 <b>Reminders:</b>",
    "card_nag": "🔁 <i>I'll repeat until you respond</i>",
    "label_repeat": "repeated reminder",
    "label_snooze": "snoozed reminder",
    "label_exact": "at the exact time",
    "label_before": "{offset} before",
    "btn_done": "✅ Done",
    "btn_delete": "🗑 Delete",
    "btn_delete_all": "🗑 Delete completely",
    "btn_edit": "✏️ Edit",
    "btn_to_list": "⬅️ To the list",
    "btn_ack": "👌 Got it",
    "btn_snooze": "⏰ {n} min",
    "btn_snooze_hour": "⏰ 1 hour",
    "btn_snooze_day": "⏰ Tomorrow",
    "tasks_empty": (
        "📭 You have no planned tasks yet.\n\n"
        "To add one, press <b>➕ New task</b>."
    ),
    "tasks_title": "📋 <b>My tasks</b> ({n})",
    "tasks_footer": "Choose a task to see the details 👇",
    "today_empty": "☀️ No tasks for today. Have a rest!",
    "today_title": "📅 <b>Today's tasks</b> ({n})",
    "task_done": "✅ <b>Done!</b>",
    "next_time": "🔄 Next time: <b>{when}</b>",
    "well_done": "Well done! 👏",
    "task_deleted": "🗑 Deleted: <s>{title}</s>",
    "task_deleted_alert": "Deleted",
    "btn_restore": "↩️ Undo",
    "task_restored": "↩️ <b>Task restored!</b>",
    "acknowledged": "👌 <i>You've seen it. The task is still on your list.</i>",
    "acknowledged_alert": "OK, I won't repeat it 👌",
    "snoozed": "⏰ <i>I'll remind you again: {when}</i>",
    "snoozed_alert": "OK 👌",
    "task_closed": "This task is already closed.",
    "task_not_found": "🤷 Task not found (it may have been deleted or completed).",

    # ---------- Tahrirlash ----------
    "edit_menu": (
        "✏️ <b>What would you like to change?</b>\n"
        "<i>📝 The Name button puts the name in the input field: edit it and send.</i>"
    ),
    "btn_edit_title": "📝 Name",
    "btn_edit_when": "🕑 Date and time",
    "btn_edit_offsets": "🔔 Reminders",
    "btn_edit_old_title": "✏️ Edit the old name",
    "edit_title": (
        "📌 Current name: <code>{title}</code>\n"
        "<i>(tap it to copy)</i>\n\n"
        "📝 <b>Write the new name</b> or press <b>✏️ Edit the old name</b> "
        "to put it in the input field."
    ),
    "edit_impossible": "This task can't be edited (it is deleted or done).",
    "edit_passed": "The task time has passed. Change the date and time first.",
    "empty_title": "📝 The name can't be empty. Write a new one.",

    # ---------- Eslatma xabari ----------
    "remind_last": "🚨 <b>Last reminder!</b>",
    "remind_again": "🔔 <b>Reminder {n}</b> (waiting for your response)",
    "remind_snoozed": "🔁 <b>Reminder</b>",
    "remind_now": "⏰ <b>It's time!</b>",
    "remind_before": "🔔 <b>In {offset}</b>",
    "remind_question": "Is it done?",

    # ---------- Sozlamalar ----------
    "settings_title": "⚙️ <b>Settings</b>",
    "row_lang": "🌐 Language: <b>{value}</b>",
    "row_tz": "🌍 Time zone: <b>{value}</b>",
    "row_now": "🕑 Your current time: <b>{value}</b>",
    "row_nag": "🔁 Strict mode: <b>{value}</b>",
    "row_voice": "🗣 Reading aloud: <b>{value}</b>",
    "row_morning": "☀️ Morning summary: <b>{value}</b>",
    "row_evening": "🌙 Evening summary: <b>{value}</b>",
    "state": "Now: <b>{value}</b>",
    "btn_lang": "🌐 Language / Til / Язык",
    "btn_alerts": "🔔 Reminders",
    "btn_digests": "📊 Summaries",
    "alerts_title": "🔔 <b>Reminders</b>",
    "digests_title": "📊 <b>Summaries</b>",
    "btn_tz": "🌍 Time zone",
    "btn_nag_settings": "🔁 Strict mode",
    "btn_sound": "🔊 Alarm melody",
    "btn_voice": "🗣 Read the task aloud",
    "btn_morning": "☀️ Morning summary",
    "btn_evening": "🌙 Evening summary",
    "lang_changed": "✅ I'll speak English now.",
    "ask_tz": "Choose your time zone:",
    "timezones": {
        "Asia/Tashkent": "Tashkent", "Asia/Almaty": "Almaty", "Asia/Dushanbe": "Dushanbe",
        "Asia/Bishkek": "Bishkek", "Europe/Moscow": "Moscow", "Europe/Istanbul": "Istanbul",
        "Asia/Dubai": "Dubai", "Asia/Seoul": "Seoul",
    },
    "nag_value": "every {interval} min, up to {count} times",
    "nag_about": (
        "🔁 <b>Strict mode</b>\n\n"
        "If you don't respond when the time comes, I repeat the reminder. "
        "Press any button and I'll stop."
    ),
    "nag_state_on": "Now: <b>on</b>, every {interval} min, up to {count} times.",
    "nag_state_off": "Now: <b>off</b>. Each reminder comes only once.",
    "btn_nag_off": "🔕 Turn off",
    "btn_nag_on": "🔁 Turn on",
    "btn_minutes": "{n} min",
    "btn_times": ("{n} time", "{n} times"),

    "voices": {"madina": "👩 Jenny", "sardor": "👨 Guy"},
    "voice_about": (
        "🗣 <b>Read the task aloud</b>\n\n"
        "When the time comes, the reminder arrives as a voice message that reads the task name twice. "
        "Press ▶️ to listen."
    ),
    "voice_privacy": "<i>If turned on, the task name is sent to a Microsoft service to create the voice.</i>",
    "voice_choose": "🗣 <b>Which voice should read?</b>\n\nChoose one and I'll send a sample right away.",
    "voice_enabled": (
        "✅ <b>Turned on: {voice}</b>\n\n"
        "I'll read the task name when the time comes: press ▶️ to listen.\n"
        "To turn it off: <b>⚙️ Settings → 🔔 Reminders → 🗣</b>"
    ),
    "voice_sample_title": "Take your medicine",
    "voice_sample": "👆 Sample: this is how reminders will sound.",
    "voice_forbidden": (
        "⚠️ Voice messages are blocked in your Telegram settings, "
        "so reminders will arrive as text."
    ),

    "sounds": {
        "elise": "Für Elise (Beethoven)", "turk_marshi": "Turkish March (Mozart)",
        "vilgelm_tell": "William Tell (Rossini)", "betxoven_5": "Symphony No. 5 (Beethoven)",
        "big_ben": "Big Ben chimes",
    },
    "sound_number": "Melody {n}",
    "sounds_sending": "Sending the melodies…",
    "sound_help": (
        "🔊 <b>Alarm melody</b>\n\n"
        "👆 Listen to the 5 melodies above and choose one. "
        "If you set it only for my messages, reminders will sound different from other chats:\n\n"
        "<b>1.</b> Open the menu of the message with the melody you like:\n"
        "   • Android: tap an empty part of the message once\n"
        "   • iPhone: press and hold the message\n"
        "   • Computer: right-click the message\n"
        "<b>2.</b> Choose <b>Save for Notifications</b> in the menu.\n"
        "<b>3.</b> On your phone, tap the bot's name at the top of the chat → <b>Notifications</b> → "
        "<b>Customize</b> → <b>Sound</b>.\n"
        "<b>4.</b> Choose that melody from the list.\n\n"
        "<i>Button names may differ slightly depending on your phone and Telegram language. "
        "There is no sound if the phone is muted or in Do Not Disturb mode.</i>"
    ),

    "digest_about_morning": (
        "☀️ <b>Morning summary</b>\n\n"
        "Every day I send yesterday's unfinished tasks and today's tasks. "
        "If there is nothing to say, I won't disturb you."
    ),
    "digest_about_evening": (
        "🌙 <b>Evening summary</b>\n\n"
        "Every evening I send a report of the day: how many tasks were planned, how many are done, "
        "how many are not, and what is planned for tomorrow. "
        "If there is nothing to say, I won't disturb you."
    ),
    "digest_ask": "What time should I send it?",
    "digest_type": "⌨️ <b>What time should the summary arrive?</b>\n\nType it, for example: <code>{example}</code>",
    "digest_not_understood": "🤔 I didn't understand the time. For example: <code>07:45</code> or <code>21:30</code>",
    "btn_digest_time": "⏰ Change the time",

    # ---------- Xulosalar ----------
    "good_morning": "☀️ <b>Good morning!</b>",
    "good_evening": "🌙 <b>Good evening!</b>",
    "hello": "📅 <b>Hello!</b>",
    "and_more": "… and {n} more",
    "missed_yesterday": "❌ <b>Not done yesterday</b> ({n}):",
    "todo_today": "📅 <b>To do today</b> ({n}):",
    "nothing_today": "📅 Nothing is planned for today.",
    "older_overdue": (
        "⚠️ {n} more task from earlier days is not done.",
        "⚠️ {n} more tasks from earlier days are not done.",
    ),
    "day_result": "📊 <b>Results of the day</b>",
    "count_planned": "📌 Planned: <b>{n}</b>",
    "count_done": "✅ Done: <b>{n}</b>",
    "count_missed": "❌ Not done: <b>{n}</b>",
    "count_later": "⏳ Still ahead: <b>{n}</b>",
    "all_done": "You've done everything, well done! 👏",
    "nothing_was_planned": "Nothing was planned for today.",
    "done_other_days": (
        "➕ You also finished {n} task from other days.",
        "➕ You also finished {n} tasks from other days.",
    ),
    "list_done": "✅ <b>Done:</b>",
    "list_missed": "❌ <b>Not done:</b>",
    "list_later": "⏳ <b>Still to do today:</b>",
    "list_tomorrow": "📅 <b>Tomorrow</b> ({n}):",
    "nothing_tomorrow": "📅 Nothing is planned for tomorrow.",

    # ---------- Telegram profili ----------
    "commands": {
        "new": "➕ New task", "tasks": "📋 My tasks", "today": "📅 Today's tasks",
        "settings": "⚙️ Settings", "help": "📖 Help", "feedback": "💬 Send feedback", "share": "📨 Share the bot", "cancel": "❌ Cancel",
    },
    "task_moved": "✅ Moved: <b>{title}</b>\n🕑 {when}",
    "reply_not_understood": "I didn't get the time 🤔\nFor example: <code>tomorrow at 9:00</code> or <code>in 30 minutes</code>",
    "btn_try": "🎯 Try it: a reminder in 1 min",
    "demo_title": "My first reminder 🎉",
    "demo_created": (
        "👌 A reminder will arrive here in 1 minute.\n\n"
        "Try its buttons: ✅ Done or ⏰ remind me later.\n"
        "Reply to a reminder with <code>tomorrow at 9:00</code> and the task moves to that time."
    ),
    "feedback_ask": "💬 Write your suggestion, problem or feedback in one message. I'll pass it to the bot's owner.",
    "feedback_thanks": "🙏 Thank you! Your feedback was delivered.",
    "feedback_failed": "😔 Couldn't send it right now. Please try again a bit later.",
    "btn_share": "📨 Share",
    "share_pick": "📨 <b>{title}</b>\n\nWho should be reminded? Tap the button below and choose a chat. That person can add the task to their reminders with one tap.",
    "btn_share_pick": "👤 Choose a chat",
    "share_task_title": "📌 {title}",
    "share_card_note": "👤 {name} wants to remind you about this. Tap the button below and I'll remind you on time.",
    "btn_remind_me_too": "🔔 Remind me too",
    "share_added": "✅ Reminder added. I'll remind you on time.",
    "share_expired": "😔 This task wasn't found: it was completed or deleted.",
    "share_own": "📌 This is your own task, it's already in your list.",
    "share_passed": "⌛ The time for this task has already passed.",
    "share_already": "👌 This task is already in your list.",
    "share_accepted": "🤝 <b>{name}</b> accepted the reminder: <b>{title}</b>",
    "group_welcome": (
        "👋 Hi! I'll remind this group about its shared tasks.\n\n"
        "➕ Add a task: <code>/new Meeting tomorrow at 10:00</code>\n"
        "👤 Assign to someone: <code>/new @Vali Report on Friday at 17:00</code> or /new as a reply to their message\n"
        "📋 Task list: /tasks, for today: /today\n"
        "↩️ Reply to a reminder with a new time to move the task.\n"
        "⚙️ Language, time zone and summaries: /settings\n\n"
        "When the bot asks a question, answer by replying to its message."
    ),
    "weekly_title": "📅 <b>Weekly report</b>",
    "weekly_done": "This week you completed {done} of {total} tasks.",
    "weekly_better": "📈 {n}% better than last week",
    "weekly_worse": "📉 {n}% lower than last week",
    "weekly_great": "👏 A great week! Keep it up.",
    "weekly_good": "💪 Good result! Next week will be even better.",
    "weekly_keep": "🙂 No worries, a new week is a new chance. Try planning a bit less.",
    "assignee_line": "👤 Assigned to: {who}",
    "assigned_notice": "📌 {who}, a new task has been assigned to you:\n<b>{title}</b>\n🕑 {when}",
    "assigned_only": "This task is assigned to {who}. Only they or the person who assigned it can change it.",
    "done_by": "👤 Done by: {who}",
    "assigned_dm": "⏰ It's time for your task in <b>{group}</b>:\n\n📌 <b>{title}</b>\n🕑 {when}",
    "share_bot_text": "📨 Send the bot to your friends: tap the button below and choose a chat.",
    "btn_share_bot": "📨 Share with friends",
    "share_bot_message": "⏰ A bot that reminds you of tasks on time. Write by text or voice, and it reminds you when it's time!",
    "share_title": "📨 Send this bot",
    "btn_open_bot": "▶️ Open the bot",
    "short_description": (
        "⏰ I remind you about your tasks on time. "
        "Write what to do and when, and leave the rest to me!\n"
        "👨‍💻 Author: zusdev.uz"
    ),
    "description": (
        "⏰ A reminder bot, so you never forget your tasks.\n\n"
        "✍️ Just write: «See the doctor tomorrow at 14:30»\n"
        "🔄 Or: «Take medicine every day at 21:00»\n"
        "🎤 No need to type: I understand voice messages too\n"
        "🔔 Reminders 2 hours, 1 hour and 15 minutes before, and on time\n"
        "✏️ Task list, editing and plans for today\n"
        "🌐 Uzbek, Russian, English\n\n"
        "🔒 Your tasks are stored only to send you reminders.\n\n"
        "Press «Start» to begin 👇"
    ),
}
