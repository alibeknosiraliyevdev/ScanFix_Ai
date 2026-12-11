"""Admin uchun Excel hisobot: 2 varaq (hujjatlar va kunlar bo'yicha faollik)."""
import io

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

TYPES = {"image": "Rasm", "pdf": "PDF", "docx": "Word", "txt": "TXT", "text": "Matn"}
HEAD_FONT = Font(bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor="1F3A68")


def _sheet(ws, header: list[str], rows: list[tuple], widths: list[int]) -> None:
    ws.append(header)
    for r in rows:
        ws.append(list(r))
    for c in ws[1]:
        c.font = HEAD_FONT
        c.fill = HEAD_FILL
    for i, w in enumerate(widths):
        ws.column_dimensions[chr(65 + i)].width = w
    ws.freeze_panes = "A2"


def build_excel(docs: list[tuple], days: list[tuple]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Hujjatlar"
    _sheet(
        ws,
        ["№", "Sana", "Foydalanuvchi", "Username", "Turi", "Sahifa/qism", "OCR tili",
         "Tuzatilgan so'zlar", "Ishonchsiz joylar", "AI xatosi (sahifa)"],
        [(r[0], r[1], r[2], ("@" + r[3]) if r[3] else "", TYPES.get(r[4], r[4]), *r[5:])
         for r in docs],
        [6, 20, 22, 18, 8, 10, 16, 18, 17, 18],
    )
    _sheet(wb.create_sheet("Kunlar"), ["Sana", "Faol foydalanuvchilar", "Ishlangan sahifalar"],
           days, [14, 22, 20])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
