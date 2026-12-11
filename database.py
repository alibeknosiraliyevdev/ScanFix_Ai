"""SQLite bazasi: 5 ta jadval (users, documents, texts, usage, settings)."""
import os

import aiosqlite

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY,          -- Telegram user id
    username    TEXT,
    full_name   TEXT,
    created_at  TEXT
);

CREATE TABLE IF NOT EXISTS documents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    file_name   TEXT,
    file_type   TEXT,                         -- 'image', 'pdf', 'docx', 'txt' yoki 'text'
    pages       INTEGER DEFAULT 1,            -- ishlangan sahifa/qismlar soni
    created_at  TEXT
);

CREATE TABLE IF NOT EXISTS texts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id  INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    lang         TEXT,                        -- OCR tili: uzb+eng yoki uzb_cyrl+rus
    raw_text     TEXT,                        -- asl OCR matni
    fixed_text   TEXT,                        -- Gemini tuzatgan matn
    corrections  INTEGER DEFAULT 0,           -- tuzatilgan so'zlar soni
    flagged      INTEGER DEFAULT 0,           -- [?...?] bilan belgilangan joylar
    failed_pages INTEGER DEFAULT 0            -- AI ishlamay qolgan sahifalar
);

CREATE TABLE IF NOT EXISTS usage (
    user_id     INTEGER NOT NULL,
    sana        TEXT NOT NULL,                -- YYYY-MM-DD (Toshkent vaqti)
    pages       INTEGER DEFAULT 0,            -- shu kuni AI bilan ishlangan sahifalar
    PRIMARY KEY (user_id, sana)
);

CREATE TABLE IF NOT EXISTS settings (
    key         TEXT PRIMARY KEY,
    value       TEXT
);
"""


def _ts() -> str:
    return config.now().strftime("%Y-%m-%d %H:%M:%S")


def _today() -> str:
    return config.now().strftime("%Y-%m-%d")


def _connect():
    return aiosqlite.connect(config.DB_PATH)


async def init_db() -> None:
    os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
    async with _connect() as db:
        await db.executescript(SCHEMA)
        await db.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES ('daily_limit', ?)",
            (str(config.DEFAULT_DAILY_LIMIT),),
        )
        await db.commit()


# --------------------------------------------------------------- foydalanuvchilar
async def save_user(user_id: int, username: str | None, full_name: str) -> None:
    async with _connect() as db:
        await db.execute(
            """INSERT INTO users (id, username, full_name, created_at) VALUES (?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET username = excluded.username,
                                             full_name = excluded.full_name""",
            (user_id, username, full_name, _ts()),
        )
        await db.commit()


async def all_user_ids() -> list[int]:
    async with _connect() as db:
        cur = await db.execute("SELECT id FROM users")
        return [r[0] for r in await cur.fetchall()]


# --------------------------------------------------------------- natijalar
async def save_result(user_id: int, file_name: str, file_type: str, pages: int, lang: str,
                      raw: str, fixed: str, corrections: int, flagged: int, failed: int) -> int:
    """Hujjat va matnlarni saqlaydi, hujjat id'sini qaytaradi."""
    async with _connect() as db:
        cur = await db.execute(
            "INSERT INTO documents (user_id, file_name, file_type, pages, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, file_name, file_type, pages, _ts()),
        )
        doc_id = cur.lastrowid
        await db.execute(
            """INSERT INTO texts (document_id, lang, raw_text, fixed_text, corrections, flagged, failed_pages)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (doc_id, lang, raw, fixed, corrections, flagged, failed),
        )
        await db.commit()
        return doc_id


async def get_history(user_id: int, limit: int = 10) -> list[tuple]:
    """Foydalanuvchining oxirgi hujjatlari: (id, file_name, pages, created_at)."""
    async with _connect() as db:
        cur = await db.execute(
            """SELECT id, file_name, pages, created_at FROM documents
               WHERE user_id = ? ORDER BY id DESC LIMIT ?""",
            (user_id, limit),
        )
        return await cur.fetchall()


async def get_document(doc_id: int, user_id: int) -> dict | None:
    """Hujjatni faqat egasiga qaytaradi (boshqa foydalanuvchi ololmaydi)."""
    async with _connect() as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            """SELECT d.id, d.file_name, d.file_type, d.pages, d.created_at,
                      t.lang, t.raw_text, t.fixed_text, t.corrections, t.flagged, t.failed_pages
               FROM documents d JOIN texts t ON t.document_id = d.id
               WHERE d.id = ? AND d.user_id = ?""",
            (doc_id, user_id),
        )
        row = await cur.fetchone()
        return dict(row) if row else None


async def delete_document(doc_id: int, user_id: int) -> bool:
    async with _connect() as db:
        cur = await db.execute("SELECT 1 FROM documents WHERE id = ? AND user_id = ?", (doc_id, user_id))
        if not await cur.fetchone():
            return False
        await db.execute("DELETE FROM texts WHERE document_id = ?", (doc_id,))
        await db.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        await db.commit()
        return True


# --------------------------------------------------------------- kunlik limit
async def get_limit() -> int:
    async with _connect() as db:
        cur = await db.execute("SELECT value FROM settings WHERE key = 'daily_limit'")
        row = await cur.fetchone()
        return int(row[0]) if row else config.DEFAULT_DAILY_LIMIT


async def set_limit(value: int) -> None:
    async with _connect() as db:
        await db.execute(
            "INSERT INTO settings (key, value) VALUES ('daily_limit', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (str(value),),
        )
        await db.commit()


async def used_today(user_id: int) -> int:
    async with _connect() as db:
        cur = await db.execute("SELECT pages FROM usage WHERE user_id = ? AND sana = ?", (user_id, _today()))
        row = await cur.fetchone()
        return row[0] if row else 0


async def add_usage(user_id: int, pages: int) -> None:
    """Faqat AI muvaffaqiyatli ishlagan sahifalar hisoblanadi.
    Kalit (user_id, sana) bo'lgani uchun har kuni yangi yozuv ochiladi va limit o'zi yangilanadi."""
    if pages <= 0:
        return
    async with _connect() as db:
        await db.execute(
            """INSERT INTO usage (user_id, sana, pages) VALUES (?, ?, ?)
               ON CONFLICT(user_id, sana) DO UPDATE SET pages = pages + excluded.pages""",
            (user_id, _today(), pages),
        )
        await db.commit()


# --------------------------------------------------------------- admin
async def stats() -> dict:
    today = _today()
    async with _connect() as db:
        async def one(q: str, args: tuple = ()):
            cur = await db.execute(q, args)
            return (await cur.fetchone())[0]

        return {
            "users": await one("SELECT COUNT(*) FROM users"),
            "active_today": await one("SELECT COUNT(*) FROM usage WHERE sana = ?", (today,)),
            "pages_today": await one("SELECT COALESCE(SUM(pages), 0) FROM usage WHERE sana = ?", (today,)),
            "documents": await one("SELECT COUNT(*) FROM documents"),
            "images": await one("SELECT COUNT(*) FROM documents WHERE file_type = 'image'"),
            "pdfs": await one("SELECT COUNT(*) FROM documents WHERE file_type = 'pdf'"),
            "texts": await one("SELECT COUNT(*) FROM documents WHERE file_type IN ('docx', 'txt', 'text')"),
            "pages_total": await one("SELECT COALESCE(SUM(pages), 0) FROM documents"),
            "corrections": await one("SELECT COALESCE(SUM(corrections), 0) FROM texts"),
            "flagged": await one("SELECT COALESCE(SUM(flagged), 0) FROM texts"),
            "failed": await one("SELECT COALESCE(SUM(failed_pages), 0) FROM texts"),
        }


async def export_rows() -> tuple[list[tuple], list[tuple]]:
    """Excel uchun: (hujjatlar, kunlar)."""
    async with _connect() as db:
        cur = await db.execute(
            """SELECT d.id, d.created_at, COALESCE(u.full_name, ''), COALESCE(u.username, ''),
                      d.file_type, d.pages, t.lang, t.corrections, t.flagged, t.failed_pages
               FROM documents d
               LEFT JOIN users u ON u.id = d.user_id
               LEFT JOIN texts t ON t.document_id = d.id
               ORDER BY d.id"""
        )
        docs = await cur.fetchall()
        cur = await db.execute(
            "SELECT sana, COUNT(*), SUM(pages) FROM usage GROUP BY sana ORDER BY sana"
        )
        days = await cur.fetchall()
        return docs, days


if __name__ == "__main__":
    import asyncio

    async def _test():
        await init_db()
        await save_user(1, "test", "Test User")
        doc_id = await save_result(1, "test.jpg", "image", 1, "uzb+eng", "asl", "tuzatilgan", 1, 0, 0)
        await add_usage(1, 1)
        print("Hujjat id:", doc_id)
        print("Tarix:", await get_history(1))
        print("Bugun ishlatilgan:", await used_today(1), "/", await get_limit())
        print("Statistika:", await stats())

    asyncio.run(_test())
