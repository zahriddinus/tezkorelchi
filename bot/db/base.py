import logging

from sqlalchemy import Connection, inspect, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from bot.db.models import Base

logger = logging.getLogger(__name__)

# Eski bazalarga qo'shiladigan ustunlar: (jadval, ustun, turi).
# NOT NULL ustunlarda DEFAULT bo'lishi shart: mavjud qatorlar ham,
# deploy orqaga qaytarilganda eski kod ham ishlayverishi uchun.
NEW_COLUMNS = [
    ("users", "language", "VARCHAR(8) NOT NULL DEFAULT 'uz'"),
    ("users", "nag_enabled", "BOOLEAN NOT NULL DEFAULT TRUE"),
    ("users", "nag_interval", "INTEGER NOT NULL DEFAULT 3"),
    ("users", "nag_count", "INTEGER NOT NULL DEFAULT 5"),
    ("users", "sound_tips_left", "INTEGER NOT NULL DEFAULT 3"),
    ("users", "voice", "VARCHAR(16) NOT NULL DEFAULT ''"),
    ("users", "digest_hour", "INTEGER NOT NULL DEFAULT 7"),
    ("users", "digest_minute", "INTEGER NOT NULL DEFAULT 0"),
    ("users", "digest_date", "VARCHAR(10) NOT NULL DEFAULT ''"),
    ("users", "evening_hour", "INTEGER NOT NULL DEFAULT 21"),
    ("users", "evening_minute", "INTEGER NOT NULL DEFAULT 0"),
    ("users", "evening_date", "VARCHAR(10) NOT NULL DEFAULT ''"),
    ("tasks", "done_at", "DATETIME"),
    ("tasks", "deleted_at", "DATETIME"),
    ("tasks", "reminder_message_id", "INTEGER"),
    ("tasks", "share_token", "VARCHAR(24)"),
    ("tasks", "assignee_id", "BIGINT"),
    ("tasks", "assignee_username", "VARCHAR(64)"),
    ("tasks", "assignee_name", "VARCHAR(255)"),
    ("tasks", "creator_id", "BIGINT"),
    ("users", "username", "VARCHAR(64)"),
    ("tasks", "nag", "BOOLEAN NOT NULL DEFAULT TRUE"),
    ("tasks", "recurrence", "VARCHAR(32) NOT NULL DEFAULT ''"),
    ("tasks", "offsets", "VARCHAR(64) NOT NULL DEFAULT ''"),
    ("reminders", "attempt", "INTEGER NOT NULL DEFAULT 0"),
]


def create_db(url: str) -> tuple[AsyncEngine, async_sessionmaker]:
    engine = create_async_engine(url, echo=False)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    return engine, sessionmaker


def _add_missing_columns(conn: Connection) -> None:
    inspector = inspect(conn)
    for table, column, ddl in NEW_COLUMNS:
        if column not in {c["name"] for c in inspector.get_columns(table)}:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
            logger.info("Baza yangilandi: %s.%s qo'shildi", table, column)


async def init_db(engine: AsyncEngine) -> None:
    """Jadvallarni yaratadi, eski bazaga yetishmayotgan ustunlarni qo'shadi."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_add_missing_columns)
