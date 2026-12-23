"""Database configuration and session management.

SQLAlchemy async setup with PostgreSQL for production-ready database operations.
"""

import logging
from typing import AsyncGenerator

from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.db_connection import is_neon_url, prepare_async_connection

logger = logging.getLogger(__name__)

# Database engine configuration
db_url, connection_args = prepare_async_connection(settings.DATABASE_URL)
is_sqlite = db_url.get_backend_name() == "sqlite"
is_postgres = db_url.get_backend_name() == "postgresql"
is_neon = is_neon_url(db_url)
engine_kwargs = {
    "echo": settings.DEBUG,
    "hide_parameters": True,
    "pool_pre_ping": True,  # Verify connections before use
    "pool_recycle": 3600,   # Recycle connections after 1 hour
    "pool_timeout": 30,     # Wait max 30s for connection from pool
}

# Configure based on database type
if is_sqlite:
    # SQLite-specific settings (development/testing)
    # timeout = busy timeout (seconds) for writers waiting on a locked DB.
    engine_kwargs["connect_args"] = {"timeout": 30, "check_same_thread": False}
    engine_kwargs.pop("pool_timeout", None)  # not valid for SQLite/NullPool
elif is_postgres:
    # PostgreSQL-specific settings (production)
    engine_kwargs["pool_size"] = 20
    engine_kwargs["max_overflow"] = 10
    engine_kwargs["connect_args"] = {
        "command_timeout": 30,  # Query timeout
        "timeout": 10,          # Connection timeout
        **connection_args,
    }
    if is_neon:
        # One Render worker, at most five active connections. Reconnect
        # after a cold start, and reuse the most recent idle connection.
        engine_kwargs.update(pool_size=3, max_overflow=2, pool_timeout=15,
                             pool_recycle=240, pool_use_lifo=True)
else:
    # Default async settings
    engine_kwargs["pool_size"] = 10
    engine_kwargs["max_overflow"] = 20

if settings.ENV == "test":
    engine_kwargs["poolclass"] = NullPool
    engine_kwargs.pop("pool_size", None)
    engine_kwargs.pop("max_overflow", None)
    engine_kwargs.pop("pool_timeout", None)
    engine_kwargs.pop("pool_recycle", None)
    engine_kwargs.pop("pool_use_lifo", None)

try:
    engine = create_async_engine(db_url, **engine_kwargs)
except Exception as e:
    logger.warning("Could not create database engine: %s", type(e).__name__)
    engine = None

# SQLite: enable WAL journaling so concurrent requests serialize instead of
# failing with "database is locked" (readers never block the writer, and
# writers queue on the busy timeout rather than erroring immediately).
if engine is not None and is_sqlite:
    from sqlalchemy import event

    @event.listens_for(engine.sync_engine, "connect")
    def _sqlite_pragmas(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA busy_timeout=30000")
        finally:
            cursor.close()

# Session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False
)

# Base class for models
metadata = MetaData(
    naming_convention={
        "ix": "ix_%(column_0_label)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s"
    }
)

Base = declarative_base(metadata=metadata)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency to get database session.
    
    Yields:
        AsyncSession: Database session
    """
    from fastapi import HTTPException
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except HTTPException:
            # Don't catch HTTP exceptions - let them pass through
            raise
        except Exception as e:
            await session.rollback()
            logger.error("Database session error: %s", type(e).__name__)
            raise
        finally:
            await session.close()

# Alias for backward compatibility
get_db_session = get_db