import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"
TESSERACT_CMD = os.getenv("TESSERACT_CMD") or None
OCR_LANG_SETS = [
    s.strip() for s in (os.getenv("OCR_LANG_SETS") or "uzb+eng,uzb_cyrl+rus").split(",") if s.strip()
]
if len(OCR_LANG_SETS) < 2:
    raise RuntimeError("OCR_LANG_SETS ikki qiymatdan iborat bo'lishi kerak: lotin,kirill (masalan uzb+eng,uzb_cyrl+rus)")

# Adminlarning Telegram ID raqamlari, vergul bilan: ADMIN_IDS=123456789,987654321
ADMIN_IDS = {int(x) for x in (os.getenv("ADMIN_IDS") or "").replace(" ", "").split(",") if x.isdigit()}

# Bir foydalanuvchi bir kunda ishlay oladigan sahifalar soni (admin bot ichida o'zgartira oladi)
DEFAULT_DAILY_LIMIT = int(os.getenv("DAILY_LIMIT") or 20)

DB_PATH = os.path.join("data", "scanfix.db")
DOCX_DIR = os.path.join("data", "docx")

# Toshkent vaqti (UTC+5). tzdata paketisiz Windows'da ham ishlashi uchun qat'iy siljish.
TZ = timezone(timedelta(hours=5))


def now() -> datetime:
    return datetime.now(TZ)


if not BOT_TOKEN or not GEMINI_API_KEY:
    raise RuntimeError(".env faylida BOT_TOKEN va GEMINI_API_KEY to'ldirilmagan")
