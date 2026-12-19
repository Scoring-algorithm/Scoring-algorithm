"""
Подключение к базе данных и управление сессиями SQLAlchemy.

URL базы берётся из настроек (DATABASE_URL), чтобы приложение можно было
запускать как с локальным scoring.db, так и с отдельной БД в тестах.
"""

from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

from backend.core.config import settings

SQLALCHEMY_DATABASE_URL = settings.database_url
_is_sqlite = SQLALCHEMY_DATABASE_URL.startswith("sqlite")

# Для SQLite нужны свои параметры подключения:
# - check_same_thread=False разрешает использовать соединение в разных потоках FastAPI;
# - timeout=30 секунд ждёт снятия блокировки, а не падает сразу.
_engine_kwargs: dict = {}
if _is_sqlite:
    _engine_kwargs["connect_args"] = {
        "check_same_thread": False,
        "timeout": 30,
    }

engine = create_engine(SQLALCHEMY_DATABASE_URL, **_engine_kwargs)


if _is_sqlite:

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        """Включает WAL и ускоряет запись для SQLite."""
        cursor = dbapi_connection.cursor()
        # WAL (Write-Ahead Logging) позволяет читать и писать одновременно
        # без взаимных блокировок.
        cursor.execute("PRAGMA journal_mode=WAL")
        # synchronous=NORMAL — безопасный компромисс между скоростью и надёжностью.
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI-зависимость: выдаёт сессию БД и гарантированно закрывает её."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
