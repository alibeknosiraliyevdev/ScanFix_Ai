import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
TESSERACT_CMD = os.getenv("TESSERACT_CMD")
OCR_LANG_SETS = os.getenv("OCR_LANG_SETS", "uzb+eng,uzb_cyrl+rus").split(",")
DB_PATH = os.path.join("data", "kitobai.db")

if not BOT_TOKEN or not GEMINI_API_KEY:
    raise RuntimeError(".env faylida BOT_TOKEN va GEMINI_API_KEY to'ldirilmagan")