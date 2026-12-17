from aiogram import Router

from bot.handlers import admin, common, edit_task, fallback, new_task, settings, tasks, voice


def get_root_router() -> Router:
    root = Router(name="root")
    # Tartib muhim: new_task "har qanday matn"ni, fallback esa "har qanday tugma"ni ushlaydi,
    # shuning uchun ular oxirida turadi
    root.include_routers(
        admin.router,
        voice.router,
        common.router,
        settings.router,
        tasks.router,
        edit_task.router,
        new_task.router,
        fallback.router,
    )
    return root
