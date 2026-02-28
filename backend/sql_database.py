from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine, AsyncSession
from sqlalchemy.orm import declarative_base
from sqlalchemy import text
from config import settings

Base = declarative_base()

engine: AsyncEngine | None = None
AsyncSessionLocal: async_sessionmaker[AsyncSession] | None = None


async def _ensure_database_exists() -> None:
    """Connect to MySQL without specifying a DB and create the database if it doesn't exist."""
    password = settings.mysql_password or ""
    no_db_url = (
        f"mysql+asyncmy://{settings.mysql_user}:{password}"
        f"@{settings.mysql_host}:{settings.mysql_port}"
    )
    temp_engine = create_async_engine(no_db_url, echo=False)
    try:
        async with temp_engine.begin() as conn:
            await conn.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{settings.mysql_db}` "
                    f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
    finally:
        await temp_engine.dispose()


async def connect_to_sql() -> None:
    global engine, AsyncSessionLocal

    # Auto-create DB if it doesn't exist
    await _ensure_database_exists()

    if engine is None:
        engine = create_async_engine(
            settings.sqlalchemy_async_url,
            echo=False,
            pool_pre_ping=True,
            pool_recycle=3600,
        )
        AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

    # Import ORM models and auto-create tables
    # This import ensures all models are registered on Base.metadata
    import orm_models  # noqa: F401

    async with engine.begin() as conn:
        # Create all tables if they do not exist
        await conn.run_sync(Base.metadata.create_all)
        # Optionally check connection
        await conn.execute(text("SELECT 1"))


async def close_sql_connection() -> None:
    global engine
    if engine is not None:
        await engine.dispose()
        engine = None


def get_async_session() -> async_sessionmaker[AsyncSession]:
    if AsyncSessionLocal is None:
        raise RuntimeError("SQL engine not initialized. Call connect_to_sql() first.")
    return AsyncSessionLocal


