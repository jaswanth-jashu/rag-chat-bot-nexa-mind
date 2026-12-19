import os
import logging
from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings

logger = logging.getLogger("nexamind.db")

settings = get_settings()

is_testing = settings.TESTING or os.environ.get("TESTING", "").lower() in ("true", "1", "yes")

if is_testing:
    DATABASE_URL = "sqlite:///:memory:"
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    from app.db.base import Base
    import app.models  # ensure all models are registered
    Base.metadata.create_all(bind=engine)
    logger.info("Database configured in TESTING mode (in-memory SQLite with pre-created tables).")
else:
    DATABASE_URL = settings.DATABASE_URL
    connect_args = {}
    engine_kwargs = {
        "pool_pre_ping": True,
    }
    if "sqlite" in DATABASE_URL:
        connect_args["check_same_thread"] = False
    else:
        engine_kwargs["pool_size"] = 10
        engine_kwargs["max_overflow"] = 20

    engine = create_engine(
        DATABASE_URL,
        connect_args=connect_args,
        **engine_kwargs
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency yielding an isolated database session.
    Automatically closes session upon request completion.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection() -> dict:
    """
    Verifies database connectivity. Used by readiness/health checks.
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "connected", "engine": engine.dialect.name}
    except Exception as e:
        logger.warning(f"Database connectivity check failed: {e}")
        return {"status": "disconnected", "error": str(e), "engine": engine.dialect.name}
