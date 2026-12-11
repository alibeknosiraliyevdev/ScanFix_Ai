import pymupdf
import pytesseract
from PIL import Image, ImageOps
import os
import config

if config.TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_CMD


def _prepare(img: Image.Image) -> Image.Image:
    img = ImageOps.exif_transpose(img)
    img = ImageOps.grayscale(img)
    if img.width < 1500:
        k = 1500 / img.width
        img = img.resize((1500, int(img.height * k)), Image.LANCZOS)
    return ImageOps.autocontrast(img)

def _detect_script(img: Image.Image) -> str:
    """Sahifa yozuvini aniqlaydi: 'Latin' yoki 'Cyrillic'."""
    try:
        osd = pytesseract.image_to_osd(img, output_type=pytesseract.Output.DICT)
        return osd.get("script", "Latin")
    except pytesseract.TesseractError:
        return "Latin"  # matn kam bo'lsa, o'zbek lotin yozuvini asosiy deb olamiz


def _ocr(img: Image.Image, lang: str | None = None) -> tuple[str, str]:
    """(matn, ishlatilgan til) qaytaradi."""
    if lang is None:
        latin, cyrillic = config.OCR_LANG_SETS[0], config.OCR_LANG_SETS[1]
        lang = cyrillic if _detect_script(img) == "Cyrillic" else latin
    text = pytesseract.image_to_string(img, lang=lang).strip()
    return text, lang


def ocr_image(path: str) -> tuple[str, str]:
    with Image.open(path) as img:
        return _ocr(_prepare(img))


def ocr_pdf(path: str, dpi: int = 300, max_pages: int = 20) -> tuple[str, str]:
    texts, lang = [], None
    with pymupdf.open(path) as doc:
        for i, page in enumerate(doc):
            if i >= max_pages:
                break
            pix = page.get_pixmap(dpi=dpi)
            img = _prepare(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
            text, lang = _ocr(img, lang)  # tilni 1-sahifadan aniqlab, qolganlarida ishlatadi
            texts.append(text)
    return "\n\n".join(texts).strip(), lang or ""


def extract_text(path: str) -> tuple[str, str]:
    if path.lower().endswith(".pdf"):
        return ocr_pdf(path)
    return ocr_image(path)

MAX_PDF_PAGES = 20

def pdf_to_images(path: str, out_dir: str, dpi: int = 250,
                  max_pages: int = MAX_PDF_PAGES) -> tuple[list[str], int]:
    """PDF sahifalarini PNG qilib saqlaydi. (rasm yo'llari, jami sahifalar) qaytaradi."""
    paths = []
    with pymupdf.open(path) as doc:
        total = len(doc)
        for i in range(min(total, max_pages)):
            pix = doc[i].get_pixmap(dpi=dpi)
            p = os.path.join(out_dir, f"page_{i + 1:03d}.png")
            pix.save(p)
            paths.append(p)
    return paths, total

if __name__ == "__main__":
    import sys
    text, lang = extract_text(sys.argv[1])
    print(f"[til: {lang}]\n")
    print(text)