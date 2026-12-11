"""Word fayl yaratish: tuzatilgan so'zlar sariq, ishonchsiz joylar qizil rang bilan ko'rsatiladi."""
import difflib
import os
import re
import time
import uuid

from docx import Document
from docx.enum.text import WD_COLOR_INDEX
from docx.shared import Pt, RGBColor

import config

FLAG_RE = re.compile(r"\[\?.*?\?\]", re.S)
RED = RGBColor(0xC0, 0x00, 0x00)


def _tokens(text: str) -> list[str]:
    return text.split()


def changed_positions(raw: str, fixed: str) -> set[int]:
    """Tuzatilgan matndagi qaysi so'zlar (tartib raqami) asl OCR matnidan farq qilishini topadi."""
    sm = difflib.SequenceMatcher(None, _tokens(raw), _tokens(fixed), autojunk=False)
    changed = set()
    for tag, _i1, _i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "insert"):
            changed.update(range(j1, j2))
    return changed


def diff_stats(raw: str, fixed: str) -> tuple[int, int]:
    """(tuzatilgan so'zlar soni, [?...?] belgilari soni)."""
    flagged = len(FLAG_RE.findall(fixed))
    flagged_words = sum(len(m.split()) for m in FLAG_RE.findall(fixed))
    corrections = max(len(changed_positions(raw, fixed)) - flagged_words, 0)
    return corrections, flagged


def _add_plain(doc: Document, title: str, text: str) -> None:
    doc.add_heading(title, level=1)
    for para in text.split("\n\n"):
        para = para.strip()
        if para:
            doc.add_paragraph(para.replace("\n", " "))


def _add_highlighted(doc: Document, title: str, raw: str, fixed: str) -> None:
    """Har bir so'zni alohida run qilib yozadi: o'zgargan so'z sariq fon, [?...?] qizil qalin."""
    doc.add_heading(title, level=1)
    changed = changed_positions(raw, fixed)
    idx = 0  # tuzatilgan matndagi so'zning umumiy tartib raqami
    for para in fixed.split("\n\n"):
        words = _tokens(para)
        if not words:
            continue
        p = doc.add_paragraph()
        in_flag = False
        for k, w in enumerate(words):
            if w.startswith("[?"):
                in_flag = True
            run = p.add_run(w + (" " if k < len(words) - 1 else ""))
            if in_flag:
                run.font.color.rgb = RED
                run.bold = True
            elif idx in changed:
                run.font.highlight_color = WD_COLOR_INDEX.YELLOW
            if in_flag and w.endswith("?]"):
                in_flag = False
            idx += 1


def _legend(doc: Document, corrections: int, flagged: int) -> None:
    p = doc.add_paragraph()
    p.add_run("Belgilar: ").bold = True
    r = p.add_run("tuzatilgan so'z")
    r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    p.add_run(f" ({corrections} ta), ")
    r = p.add_run("[?ishonchsiz joy?]")
    r.font.color.rgb = RED
    r.bold = True
    p.add_run(f" ({flagged} ta) – asl sahifa bilan solishtirib tekshiring.")


def create_docx(raw: str, fixed: str, out_dir: str = config.DOCX_DIR) -> str:
    """Word fayl yaratadi va uning yo'lini qaytaradi."""
    os.makedirs(out_dir, exist_ok=True)

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(14)

    corrections, flagged = diff_stats(raw, fixed)
    doc.add_heading("ScanFix AI natijasi", level=0)
    _legend(doc, corrections, flagged)
    _add_highlighted(doc, "Tuzatilgan matn", raw, fixed)
    doc.add_page_break()
    _add_plain(doc, "Asl matn (OCR)", raw)

    name = f"scanfix_{config.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:6]}.docx"
    path = os.path.join(out_dir, name)
    doc.save(path)
    return path


def read_docx(path: str) -> str:
    """Word fayldan matnni hujjatdagi tartibida oladi: abzatslar va jadval qatorlari."""
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(path)
    parts = []
    for el in doc.element.body.iterchildren():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "p":
            t = Paragraph(el, doc).text.strip()
            if t:
                parts.append(t)
        elif tag == "tbl":
            for row in Table(el, doc).rows:
                cells = []
                for c in row.cells:
                    t = c.text.strip()
                    if t and t not in cells:  # birlashtirilgan kataklar takrorlanmasin
                        cells.append(t)
                if cells:
                    parts.append(" | ".join(cells))
    return "\n\n".join(parts)


def read_txt(path: str) -> str:
    with open(path, "rb") as f:
        data = f.read()
    for enc in ("utf-8-sig", "cp1251"):
        try:
            return data.decode(enc).strip()
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace").strip()


def cleanup_old(out_dir: str = config.DOCX_DIR, days: int = 7) -> int:
    """days kundan eski .docx fayllarni o'chiradi. Matn bazada qoladi, Word kerak bo'lsa qayta yaratiladi."""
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

    path = sys.argv[1]
    raw, _ = extract_text(path)
    img = None if path.lower().endswith(".pdf") else path
    fixed = asyncio.run(correct_text(raw, img))
    print("Tuzatishlar, belgilar:", diff_stats(raw, fixed))
    print("Saqlandi:", create_docx(raw, fixed))
