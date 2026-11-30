from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings


class Base(DeclarativeBase):
    pass


def _create_engine():
    if settings.database_url.startswith("sqlite"):
        is_memory_database = settings.database_url in {"sqlite://", "sqlite:///:memory:"}
        options = {"connect_args": {"check_same_thread": False}}
        if is_memory_database:
            options["poolclass"] = StaticPool
        database_engine = create_engine(settings.database_url, **options)

        @event.listens_for(database_engine, "connect")
        def enable_foreign_keys(connection, _record):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return database_engine
    return create_engine(settings.database_url, pool_pre_ping=True)


engine = _create_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session
