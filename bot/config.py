import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    bot_token: str
    database_url: str
    default_timezone: str
    admin_id: int | None  # zaxira nusxalar va admin buyruqlari shu Telegram ID ga
    healthcheck_url: str | None = None  # healthchecks.io havolasi (maxfiy)
    gemini_api_key: str | None = None  # ovozli xabarni matnga aylantirish uchun (maxfiy), bo'lmasa o'chiq
    gemini_model: str = "gemini-flash-latest"

    @property
    def sqlite_path(self) -> str | None:
        """SQLite fayl yo'li ('sqlite+aiosqlite:///bot.db' -> 'bot.db'), boshqa baza bo'lsa None."""
        prefix = "sqlite+aiosqlite:///"
        return self.database_url[len(prefix):] if self.database_url.startswith(prefix) else None


def load_config() -> Config:
    load_dotenv()

    token = os.getenv("BOT_TOKEN")
    if not token:
        raise RuntimeError("BOT_TOKEN .env faylda ko'rsatilmagan")

    admin_id = os.getenv("ADMIN_ID", "").strip()
    if admin_id and not admin_id.isdigit():
        raise RuntimeError("ADMIN_ID faqat raqam bo'lishi kerak (Telegram ID)")

    return Config(
        bot_token=token,
        database_url=os.getenv("DATABASE_URL", "sqlite+aiosqlite:///bot.db"),
        default_timezone=os.getenv("DEFAULT_TIMEZONE", "Asia/Tashkent"),
        admin_id=int(admin_id) if admin_id else None,
        healthcheck_url=os.getenv("HEALTHCHECK_URL", "").strip() or None,
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip() or None,
        gemini_model=os.getenv("GEMINI_MODEL", "").strip() or Config.gemini_model,
    )
