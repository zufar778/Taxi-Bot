from typing import AsyncGenerator
import logging
import socket
from urllib.parse import urlparse
# pyrefly: ignore [missing-import]
from sqlalchemy import event, text
# pyrefly: ignore [missing-import]
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
# pyrefly: ignore [missing-import]
from sqlalchemy.orm import DeclarativeBase
from app.config import settings

logger = logging.getLogger(__name__)

class Base(DeclarativeBase):
    pass

def get_db_url_with_fallback() -> str:
    pg_url = settings.DATABASE_URL
    sqlite_url = "sqlite+aiosqlite:///./taxibot.db"
    try:
        import struct
        parsed = urlparse(pg_url.replace("postgresql+asyncpg://", "http://"))
        host = parsed.hostname or "localhost"
        port = parsed.port or 5432
        sock = socket.create_connection((host, port), timeout=2.0)
        # PostgreSQL SSLRequest: 8 bayt uzunlik + 80877103 maxsus kod
        ssl_request = struct.pack('!II', 8, 80877103)
        sock.sendall(ssl_request)
        response = sock.recv(1)
        sock.close()
        # PostgreSQL 'S' (SSL qo'llab-quvvatlaydi) yoki 'N' (SSL yo'q) javob beradi
        if response in (b'S', b'N'):
            logger.info("Successfully reached PostgreSQL. Using PostgreSQL.")
            return pg_url
        else:
            logger.info("Port %d ochiq, lekin PostgreSQL emas. SQLite ishlatilmoqda.", port)
            return sqlite_url
    except Exception as e:
        logger.info("PostgreSQL mavjud emas. Mahalliy SQLite ishlatilmoqda (taxibot.db).")
        return sqlite_url

DB_URL = get_db_url_with_fallback()

_engine_kwargs: dict = {
    "echo": False,
    "future": True,
    "pool_pre_ping": True if "sqlite" not in DB_URL else False,
}
if "sqlite" in DB_URL:
    # Bot va admin panel bir vaqtda ishlaganda lock kamayishi uchun
    _engine_kwargs["connect_args"] = {"timeout": 30}

engine = create_async_engine(DB_URL, **_engine_kwargs)


@event.listens_for(engine.sync_engine, "connect")
def _sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    if "sqlite" not in DB_URL:
        return
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=30000")
    cursor.close()

SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

def _migrate_sqlite_columns(connection) -> None:
    """Mavjud SQLite jadvallarga yangi ustunlarni qo'shish (create_all o'zgartirmaydi)."""
    if "sqlite" not in DB_URL:
        return

    migrations: list[tuple[str, str, str]] = [
        ("users", "latitude", "REAL"),
        ("users", "longitude", "REAL"),
        ("users", "car_number", "TEXT"),
        ("users", "car_photo_id", "TEXT"),
        ("trips", "price", "INTEGER DEFAULT 25000"),
        ("orders", "male_count", "INTEGER DEFAULT 0"),
        ("orders", "female_count", "INTEGER DEFAULT 0"),
        ("passenger_searches", "male_count", "INTEGER DEFAULT 0"),
        ("passenger_searches", "female_count", "INTEGER DEFAULT 0"),
        ("users", "language", "VARCHAR(10) DEFAULT 'latin'"),
    ]

    for table, column, col_type in migrations:
        rows = connection.execute(text(f"PRAGMA table_info({table})")).fetchall()
        if not rows:
            continue
        existing = {row[1] for row in rows}
        if column in existing:
            continue
        connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}"))
        logger.info("SQLite migration: added %s.%s", table, column)


async def init_db():
    """Yangi jadvallar va yetishmayotgan ustunlarni yaratish."""
    import app.models  # noqa: F401 — barcha modellarni yuklash
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await conn.run_sync(_migrate_sqlite_columns)
            
            # Standart sozlamalarni bazada yo'q bo'lsa yaratish (Seeding)
            res = await conn.execute(text("SELECT key FROM bot_settings"))
            existing_keys = {row[0] for row in res.fetchall()}
            
            defaults = [
                {"key": "contact_title", "value": "📞 Aloqa bo'limi", "description": "Aloqa bo'limi sarlavhasi"},
                {"key": "contact_phone", "value": "+998 99 123 45 67", "description": "Bog'lanish uchun telefon raqami"},
                {"key": "contact_telegram", "value": "@xorazm_taxi_admin", "description": "Admin telegram foydalanuvchi nomi"},
                {"key": "contact_description", "value": "Tizim faqat Xorazm tumanlari uchun ishlaydi.", "description": "Aloqa bo'limi ostidagi izoh"},
            ]
            
            for item in defaults:
                if item["key"] not in existing_keys:
                    await conn.execute(
                        text("INSERT INTO bot_settings (key, value, description) VALUES (:key, :value, :description)"),
                        item
                    )
        logger.info("Database tables checked/created and seeded.")
    except Exception as e:
        logger.warning("init_db skipped or deferred: %s", e)

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
