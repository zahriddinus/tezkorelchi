from aiogram import Router

from bot.handlers import common, new_task, settings, tasks


def get_root_router() -> Router:
    root = Router(name="root")
    # Tartib muhim: new_task oxirida, chunki unda "har qanday matn" handleri bor
    root.include_routers(
        common.router,
        settings.router,
        tasks.router,
        new_task.router,
    )
    return root
