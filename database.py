import os

import aiosqlite

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY,          -- Telegram user id
    username    TEXT,
    full_name   TEXT,
    created_at  TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS documents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    file_name   TEXT,
    file_type   TEXT,                         -- 'image' yoki 'pdf'
    created_at  TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS texts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL REFERENCES documents(id),
    lang        TEXT,
    raw_text    TEXT,
    fixed_text  TEXT,
    docx_path   TEXT,
    created_at  TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


async def init_db() -> None:
    os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
    async with aiosqlite.connect(config.DB_PATH) as db:
        await db.executescript(SCHEMA)
        await db.commit()


async def save_user(user_id: int, username: str | None, full_name: str) -> None:
    async with aiosqlite.connect(config.DB_PATH) as db:
        await db.execute(
            """INSERT INTO users (id, username, full_name) VALUES (?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET username = excluded.username,
                                             full_name = excluded.full_name""",
            (user_id, username, full_name),
        )
        await db.commit()


async def save_result(
    user_id: int,
    file_name: str,
    file_type: str,
    lang: str,
    raw: str,
    fixed: str,
    docx_path: str,
) -> int:
    """Hujjat va matnlarni saqlaydi, hujjat id'sini qaytaradi."""
    async with aiosqlite.connect(config.DB_PATH) as db:
        cur = await db.execute(
            "INSERT INTO documents (user_id, file_name, file_type) VALUES (?, ?, ?)",
            (user_id, file_name, file_type),
        )
        doc_id = cur.lastrowid
        await db.execute(
            """INSERT INTO texts (document_id, lang, raw_text, fixed_text, docx_path)
               VALUES (?, ?, ?, ?, ?)""",
            (doc_id, lang, raw, fixed, docx_path),
        )
        await db.commit()
        return doc_id


async def get_history(user_id: int, limit: int = 5) -> list[tuple]:
    """Foydalanuvchining oxirgi hujjatlari: (id, file_name, created_at)."""
    async with aiosqlite.connect(config.DB_PATH) as db:
        cur = await db.execute(
            """SELECT id, file_name, created_at FROM documents
               WHERE user_id = ? ORDER BY id DESC LIMIT ?""",
            (user_id, limit),
        )
        return await cur.fetchall()


if __name__ == "__main__":
    import asyncio

    async def _test():
        await init_db()
        await save_user(1, "test", "Test User")
        doc_id = await save_result(1, "test.jpg", "image", "uzb+eng", "asl", "tuzatilgan", "data/x.docx")
        print("Hujjat id:", doc_id)
        print("Tarix:", await get_history(1))

    asyncio.run(_test())