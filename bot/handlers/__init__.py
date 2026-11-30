from aiogram import Router

from bot.handlers import admin, common, edit_task, new_task, settings, tasks


def get_root_router() -> Router:
    root = Router(name="root")
    # Tartib muhim: new_task oxirida, chunki unda "har qanday matn" handleri bor
    root.include_routers(
        admin.router,
        common.router,
        settings.router,
        tasks.router,
        edit_task.router,
        new_task.router,
    )
    return root
