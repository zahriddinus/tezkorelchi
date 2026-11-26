from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from bot.db.models import Base


def create_db(url: str) -> tuple[AsyncEngine, async_sessionmaker]:
    engine = create_async_engine(url, echo=False)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    return engine, sessionmaker


async def init_db(engine: AsyncEngine) -> None:
    """Jadvallarni yaratadi (agar yo'q bo'lsa)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
