"""Thiết lập kết nối SQLAlchemy, session và bật khóa ngoại cho SQLite."""

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings


class Base(DeclarativeBase):
    """Lớp cơ sở cho toàn bộ ORM model."""

    pass


def _create_engine():
    """Khởi tạo SQLAlchemy engine phù hợp với SQLite (local/test) hoặc DB khác."""
    if settings.database_url.startswith("sqlite"):
        is_memory_database = settings.database_url in {"sqlite://", "sqlite:///:memory:"}
        # SQLite mặc định kiểm tra thread; cần tắt để FastAPI xử lý nhiều request đồng thời.
        options = {"connect_args": {"check_same_thread": False}}
        if is_memory_database:
            # StaticPool giữ nguyên một kết nối duy nhất cho DB in-memory khi chạy pytest.
            options["poolclass"] = StaticPool
        database_engine = create_engine(settings.database_url, **options)

        @event.listens_for(database_engine, "connect")
        def enable_foreign_keys(connection, _record):
            # SQLite tắt PRAGMA foreign_keys theo mặc định, phải bật mỗi lần mở kết nối.
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return database_engine
    return create_engine(settings.database_url, pool_pre_ping=True)


engine = _create_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Dependency cung cấp DB session cho mỗi request và tự động đóng sau khi xong."""
    with SessionLocal() as session:
        yield session
