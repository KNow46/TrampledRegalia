from collections.abc import AsyncIterator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import settings


def _async_database_url(database_url: str) -> str:
    if database_url.startswith("sqlite+"):
        return database_url
    if database_url.startswith("sqlite:"):
        return database_url.replace("sqlite:", "sqlite+aiosqlite:", 1)
    return database_url


def _connect_args(database_url: str) -> dict[str, bool]:
    if database_url.startswith("sqlite"):
        return {"check_same_thread": False}
    return {}


database_url = _async_database_url(settings.database_url)

engine = create_async_engine(
    database_url,
    echo=settings.sql_echo,
    connect_args=_connect_args(database_url),
)


if database_url.startswith("sqlite"):
    # SQLite ignores foreign keys (and ON DELETE rules) unless each connection turns them on.
    @event.listens_for(engine.sync_engine, "connect")
    def _enable_foreign_keys(dbapi_connection, connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


async def get_session() -> AsyncIterator[AsyncSession]:
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session
