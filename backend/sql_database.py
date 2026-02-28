from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine, AsyncSession
from sqlalchemy.orm import declarative_base
from sqlalchemy import text
from config import settings

Base = declarative_base()

engine: AsyncEngine | None = None
AsyncSessionLocal: async_sessionmaker[AsyncSession] | None = None


async def connect_to_sql() -> None:
    global engine, AsyncSessionLocal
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


