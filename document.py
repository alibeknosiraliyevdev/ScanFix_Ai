import os
import time
import uuid
from datetime import datetime

from docx import Document
from docx.shared import Pt


def _add_text(doc: Document, title: str, text: str) -> None:
    doc.add_heading(title, level=1)
    for para in text.split("\n\n"):
        para = para.strip()
        if para:
            doc.add_paragraph(para.replace("\n", " "))


def create_docx(raw: str, fixed: str, out_dir: str = "data/docx") -> str:
    """Word fayl yaratadi va uning yo'lini qaytaradi."""
    os.makedirs(out_dir, exist_ok=True)

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(14)

    doc.add_heading("ScanFix Ai natijasi", level=0)
    _add_text(doc, "Tuzatilgan matn", fixed)
    doc.add_page_break()
    _add_text(doc, "Asl matn (OCR)", raw)

    name = f"scanfix_{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:6]}.docx"
    path = os.path.join(out_dir, name)
    doc.save(path)
    return path

def cleanup_old(out_dir: str = "data/docx", days: int = 7) -> int:
    """days kundan eski .docx fayllarni o'chiradi, nechta o'chirganini qaytaradi."""
    if not os.path.isdir(out_dir):
        return 0
    limit = time.time() - days * 86400
    removed = 0
    for name in os.listdir(out_dir):
        if not name.endswith(".docx"):
            continue
        p = os.path.join(out_dir, name)
        if os.path.getmtime(p) < limit:
            os.remove(p)
            removed += 1
    return removed

if __name__ == "__main__":
    import asyncio
    import sys

    from gemini import correct_text
    from ocr import extract_text

    raw, _ = extract_text(sys.argv[1])
    fixed = asyncio.run(correct_text(raw))
    print("Saqlandi:", create_docx(raw, fixed))