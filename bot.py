import asyncio
import logging
import os
import tempfile

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import FSInputFile, Message

import config
import database
from document import cleanup_old, create_docx
from gemini import correct_text
from ocr import MAX_PDF_PAGES, ocr_image, pdf_to_images

logging.basicConfig(level=logging.INFO)

bot = Bot(token=config.BOT_TOKEN)
dp = Dispatcher()

# Bir vaqtda ko'pi bilan 2 ta OCR ishlasin (kompyuter qotib qolmasligi uchun)
ocr_slots = asyncio.Semaphore(2)

WELCOME = (
    "Salom! Men ScanFix AI botiman.\n\n"
    "Kitob sahifasining rasmini yoki PDF faylini yuboring, men undagi matnni "
    "ajratib olaman, imlo va tinish belgilarini tuzataman va Word fayl tayyorlayman.\n\n"
    "Maslahat: rasmni \"fayl\" sifatida yuboring (skrepka tugmasi, keyin File). "
    "Oddiy rasmni Telegram siqib yuboradi va OCR aniqligi pasayadi.\n\n"
    "Buyruqlar:\n/history - oxirgi hujjatlaringiz"
)


def split_message(text: str, limit: int = 4000) -> list[str]:
    """Telegram 4096 belgidan uzun xabar yuborishga ruxsat bermaydi."""
    parts, current = [], ""
    for line in text.split("\n"):
        if current and len(current) + len(line) + 1 > limit:
            parts.append(current)
            current = ""
        while len(line) > limit:  # juda uzun bitta qator
            parts.append(line[:limit])
            line = line[limit:]
        current += ("\n" if current else "") + line
    if current:
        parts.append(current)
    return parts


async def send_long(message: Message, title: str, text: str) -> None:
    await message.answer(title)
    for part in split_message(text):
        await message.answer(part)


@dp.message(Command("start"))
async def cmd_start(message: Message) -> None:
    u = message.from_user
    await database.save_user(u.id, u.username, u.full_name)
    await message.answer(WELCOME)


@dp.message(Command("history"))
async def cmd_history(message: Message) -> None:
    rows = await database.get_history(message.from_user.id)
    if not rows:
        await message.answer("Hali hujjat yuborilmagan.")
        return
    lines = [f"{i}. {name} ({created})" for i, name, created in rows]
    await message.answer("Oxirgi hujjatlaringiz:\n\n" + "\n".join(lines))


async def process_file(message: Message, file_id: str, file_name: str, file_type: str) -> None:
    u = message.from_user
    await database.save_user(u.id, u.username, u.full_name)
    status = await message.answer("Qabul qildim, matnni ajratyapman...")

    try:
        raws, fixeds, langs = [], [], set()
        failed = 0
        total = 1

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, os.path.basename(file_name) or "file")
            await bot.download(file_id, destination=path)

            if file_type == "pdf":
                pages, total = await asyncio.to_thread(pdf_to_images, path, tmp)
            else:
                pages = [path]

            for i, page in enumerate(pages, 1):
                if len(pages) > 1:
                    await status.edit_text(f"Sahifa {i}/{len(pages)} ishlanmoqda...")

                async with ocr_slots:
                    raw, lang = await asyncio.to_thread(ocr_image, page)
                if not raw.strip():
                    continue

                try:
                    fixed = await correct_text(raw, page)
                    if not fixed.strip():
                        fixed = raw
                        failed += 1
                except Exception:
                    logging.exception("Gemini xatosi (sahifa %s)", i)
                    fixed = raw  # xato bo'lsa, asl matn qoladi
                    failed += 1

                raws.append(raw)
                fixeds.append(fixed)
                langs.add(lang)

        if not raws:
            await status.edit_text(
                "Matn topilmadi. Matnli sahifani aniqroq, yorug' joyda "
                "va tekis suratga olib, \"fayl\" sifatida qayta yuboring."
            )
            return

        raw_all = "\n\n".join(raws)
        fixed_all = "\n\n".join(fixeds)
        docx_path = await asyncio.to_thread(create_docx, raw_all, fixed_all)
        await database.save_result(
            u.id, file_name, file_type, ",".join(sorted(langs)), raw_all, fixed_all, docx_path
        )

        await status.delete()
        if len(fixed_all) <= 8000:
            await send_long(message, "TUZATILGAN MATN:", fixed_all)
            await send_long(message, "ASL MATN (OCR):", raw_all)
        else:
            await message.answer("Matn uzun, shuning uchun to'liq natija Word faylda.")

        notes = ["[?...?] bilan belgilangan joylar ishonchsiz. Ularni asl matn bilan solishtirib tekshiring."]
        if total > len(pages):
            notes.append(f"PDF'da {total} sahifa bor, dastlabki {MAX_PDF_PAGES} tasi ishlandi.")
        if failed:
            notes.append(f"{failed} ta sahifada imlo tekshiruvi ishlamadi, ular asl OCR matni bilan qoldi.")
        await message.answer("\n".join(notes))
        await message.answer_document(FSInputFile(docx_path), caption="Word fayl")

    except Exception:
        logging.exception("Faylni qayta ishlashda xato")
        text = "Xatolik yuz berdi. Birozdan keyin qayta urinib ko'ring."
        try:
            await status.edit_text(text)
        except Exception:  # status xabari allaqachon o'chirilgan bo'lishi mumkin
            await message.answer(text)


@dp.message(F.photo)
async def on_photo(message: Message) -> None:
    photo = message.photo[-1]  # eng katta o'lcham
    await process_file(message, photo.file_id, f"{photo.file_unique_id}.jpg", "image")


@dp.message(F.document)
async def on_document(message: Message) -> None:
    doc = message.document
    mime = doc.mime_type or ""
    name = doc.file_name or doc.file_unique_id

    if mime == "application/pdf" or name.lower().endswith(".pdf"):
        file_type = "pdf"
    elif mime.startswith("image/"):
        file_type = "image"
    else:
        await message.answer("Faqat rasm (JPG, PNG) yoki PDF fayl yuboring.")
        return

    if doc.file_size and doc.file_size > 20 * 1024 * 1024:
        await message.answer("Fayl 20 MB dan katta. Kichikroq fayl yuboring.")
        return

    await process_file(message, doc.file_id, name, file_type)


@dp.message()
async def fallback(message: Message) -> None:
    await message.answer("Kitob sahifasining rasmini yoki PDF faylini yuboring. /start - yo'riqnoma.")

async def cleanup_loop() -> None:
    while True:
        removed = await asyncio.to_thread(cleanup_old)
        if removed:
            logging.info("%s ta eski Word fayl o'chirildi", removed)
        await asyncio.sleep(6 * 3600)


async def main() -> None:
    await database.init_db()
    cleanup_task = asyncio.create_task(cleanup_loop())
    try:
        await dp.start_polling(bot)
    finally:
        cleanup_task.cancel()

if __name__ == "__main__":
    asyncio.run(main())