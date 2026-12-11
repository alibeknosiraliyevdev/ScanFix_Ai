# =====================================================================
#  ScanFix AI — kitob sahifalarining skanidan matn ajratib,
#  xatolarini tuzatuvchi Telegram bot
#
#  OCR: Tesseract  |  AI: Google Gemini  |  Bot: aiogram 3  |  Baza: SQLite
# =====================================================================
import asyncio
import logging
import os
import random
import tempfile
from collections import defaultdict

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (BufferedInputFile, CallbackQuery, FSInputFile, InlineKeyboardButton,
                           InlineKeyboardMarkup, KeyboardButton, Message, ReplyKeyboardMarkup)

import config
import database
from document import cleanup_old, create_docx, diff_stats, read_docx, read_txt
from gemini import chunks, correct_text
from ocr import MAX_PDF_PAGES, ocr_image, pdf_to_images
from report import build_excel

# ---------------------------------------------------------------------
# 1. Sozlamalar
# ---------------------------------------------------------------------
logging.basicConfig(level=logging.INFO)

bot = Bot(token=config.BOT_TOKEN)
dp = Dispatcher()

ocr_slots = asyncio.Semaphore(2)              # bir vaqtda ko'pi bilan 2 ta OCR (kompyuter qotmasligi uchun)
user_locks = defaultdict(asyncio.Lock)        # bitta foydalanuvchining fayllari navbat bilan ishlanadi

ALLOWED_IMAGES = {"image/jpeg", "image/png", "image/webp"}
MAX_FILE_MB = 20
TEXT_IN_CHAT = 3800                           # bundan uzun matn faqat faylda yuboriladi


def is_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS


# ---------------------------------------------------------------------
# 2. Tugmalar va matnlar
# ---------------------------------------------------------------------
BTN_SCAN = "📷 Skan yuborish"
BTN_HISTORY = "🗂 Tarix"
BTN_HELP = "ℹ️ Yordam"
BTN_STATS = "📊 Statistika"
BTN_LIMIT = "⚙️ Limit"
BTN_EXCEL = "📥 Excel hisobot"
BTN_BROADCAST = "📢 E'lon"
BTN_CANCEL = "❌ Bekor qilish"


def main_menu(user_id: int) -> ReplyKeyboardMarkup:
    rows = [[KeyboardButton(text=BTN_SCAN)],
            [KeyboardButton(text=BTN_HISTORY), KeyboardButton(text=BTN_HELP)]]
    if is_admin(user_id):
        rows += [[KeyboardButton(text=BTN_STATS), KeyboardButton(text=BTN_LIMIT)],
                 [KeyboardButton(text=BTN_EXCEL), KeyboardButton(text=BTN_BROADCAST)]]
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


CANCEL_KB = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=BTN_CANCEL)]], resize_keyboard=True)


def result_kb(doc_id: int, with_delete: bool = False) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text="🔤 Asl matn", callback_data=f"r:raw:{doc_id}"),
             InlineKeyboardButton(text="📝 TXT", callback_data=f"r:txt:{doc_id}"),
             InlineKeyboardButton(text="📄 Word", callback_data=f"r:doc:{doc_id}")]]
    if with_delete:
        rows.append([InlineKeyboardButton(text="🗑 O'chirish", callback_data=f"h:del:{doc_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


WELCOME = (
    "Salom! Men ScanFix AI botiman.\n\n"
    "Kitob sahifasining rasmini yoki PDF faylini yuboring: matnni ajratib olaman, "
    "OCR, imlo va tinish belgilari xatolarini tuzataman va Word fayl tayyorlayman.\n\n"
    "Word (.docx), .txt fayl yoki shu yerga yozilgan matnni ham tuzataman.\n\n"
    "Pastdagi menyudan foydalaning 👇"
)

SCAN_HELP = (
    "📷 Rasm yoki PDF yuboring.\n\n"
    "• Rasmni «fayl» sifatida yuboring (📎 → Fayl). Oddiy rasmni Telegram siqadi va aniqlik pasayadi.\n"
    "• Sahifani tekis, yorug' joyda, soyasiz suratga oling.\n"
    f"• PDF: ko'pi bilan {MAX_PDF_PAGES} sahifa, fayl {MAX_FILE_MB} MB gacha.\n"
    "• Lotin va kirill yozuvi avtomatik aniqlanadi.\n\n"
    "📝 Matn tayyor bo'lsa: Word (.docx) yoki .txt faylni yuboring yoki matnni shu yerga yozing "
    "(bitta so'z ham bo'ladi). Bunda OCR kerak emas, faqat AI tuzatadi."
)

TIPS = [
    "Sahifani kamera bilan to'g'ridan-to'g'ri, burchaksiz suratga oling: OCR aniqligi sezilarli oshadi.",
    "Rasmni «fayl» sifatida yuborsangiz, Telegram uni siqmaydi va matn aniqroq o'qiladi.",
    "Word fayldagi sariq so'zlar AI tuzatgan joylar, qizil [?...?] esa qo'lda tekshirish kerak bo'lgan joylar.",
    "Ko'p sahifali kitob bobini bitta PDF qilib yuborsangiz, natija bitta Word faylga yig'iladi.",
    "Tarix bo'limidan oldingi natijalarni qayta ochib, Word yoki TXT faylni yana olishingiz mumkin.",
]


class AdminStates(StatesGroup):
    limit = State()
    broadcast = State()


# ---------------------------------------------------------------------
# 3. Yordamchi funksiyalar
# ---------------------------------------------------------------------
def split_message(text: str, limit: int = 4000) -> list[str]:
    """Telegram 4096 belgidan uzun xabar yuborishga ruxsat bermaydi."""
    parts, current = [], ""
    for line in text.split("\n"):
        if current and len(current) + len(line) + 1 > limit:
            parts.append(current)
            current = ""
        while len(line) > limit:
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


async def remaining_today(user_id: int) -> tuple[int, int]:
    """(qolgan sahifalar, kunlik limit)."""
    limit = await database.get_limit()
    return max(limit - await database.used_today(user_id), 0), limit


async def safe_edit(status: Message, text: str) -> None:
    try:
        await status.edit_text(text)
    except Exception:
        pass


# ---------------------------------------------------------------------
# 4. /start, yordam, tarix, bekor qilish
# ---------------------------------------------------------------------
@dp.message(F.text == BTN_CANCEL)
async def cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Bekor qilindi.", reply_markup=main_menu(message.from_user.id))


@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    u = message.from_user
    await database.save_user(u.id, u.username, u.full_name)
    text = WELCOME + ("\n\n👑 Siz adminsiz: admin tugmalari ham ko'rinadi." if is_admin(u.id) else "")
    await message.answer(text, reply_markup=main_menu(u.id))


@dp.message(F.text == BTN_SCAN)
async def scan_help(message: Message) -> None:
    await message.answer(SCAN_HELP)


@dp.message(Command("help"))
@dp.message(F.text == BTN_HELP)
async def cmd_help(message: Message) -> None:
    left, limit = await remaining_today(message.from_user.id)
    await message.answer(
        "ℹ️ Bot qanday ishlaydi\n\n"
        "1. Rasm yoki PDF yuborasiz.\n"
        "2. Tesseract OCR matnni ajratadi (lotin/kirill avtomatik).\n"
        "3. Gemini AI sahifa rasmiga qarab OCR, imlo va tinish xatolarini tuzatadi.\n"
        "4. Tuzatilgan matn, asl matn va Word fayl keladi.\n\n"
        "Word (.docx), .txt fayl yoki yozilgan matn yuborsangiz, OCR'siz to'g'ridan-to'g'ri AI tuzatadi.\n\n"
        "Word faylda sariq – tuzatilgan so'zlar, qizil [?...?] – AI ishonch hosil qilolmagan joylar.\n"
        "⚠️ AI ham xato qilishi mumkin: muhim matnni asl sahifa bilan solishtiring.\n\n"
        f"📄 Bugun qolgan limit: {left} / {limit} sahifa.\n\n"
        "Buyruqlar: /start, /history, /help"
    )


@dp.message(Command("history"))
@dp.message(F.text == BTN_HISTORY)
async def cmd_history(message: Message) -> None:
    rows = await database.get_history(message.from_user.id)
    if not rows:
        await message.answer("Hali hujjat yuborilmagan.")
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"{created[:16]} · {name[:22]} ({pages} b.)", callback_data=f"h:open:{doc_id}")]
        for doc_id, name, pages, created in rows
    ])
    await message.answer("🗂 Oxirgi hujjatlaringiz (ochish uchun bosing):", reply_markup=kb)


# ---------------------------------------------------------------------
# 5. Qabul qilish: rasm, PDF, Word, TXT fayl va yozilgan matn
# ---------------------------------------------------------------------
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@dp.message(F.photo)
async def on_photo(message: Message) -> None:
    photo = message.photo[-1]  # eng katta o'lcham
    await process_file(message, "image", f"{photo.file_unique_id}.jpg", file_id=photo.file_id)


@dp.message(F.document)
async def on_document(message: Message) -> None:
    doc = message.document
    mime = doc.mime_type or ""
    name = doc.file_name or doc.file_unique_id
    low = name.lower()

    if mime == "application/pdf" or low.endswith(".pdf"):
        file_type = "pdf"
    elif mime in ALLOWED_IMAGES:
        file_type = "image"
    elif mime == DOCX_MIME or low.endswith(".docx"):
        file_type = "docx"
    elif mime == "text/plain" or low.endswith(".txt"):
        file_type = "txt"
    elif low.endswith(".doc"):
        await message.answer("❗ Eski .doc formati qo'llab-quvvatlanmaydi. Faylni Word'da «.docx» qilib saqlab, qayta yuboring.")
        return
    else:
        await message.answer("❗ Rasm (JPG, PNG, WEBP), PDF, Word (.docx) yoki .txt fayl yuboring.")
        return

    if doc.file_size and doc.file_size > MAX_FILE_MB * 1024 * 1024:
        await message.answer(f"❗ Fayl {MAX_FILE_MB} MB dan katta. Kichikroq fayl yuboring.")
        return

    await process_file(message, file_type, name, file_id=doc.file_id)


async def on_text(message: Message) -> None:
    """Telegram'da yozilgan (yoki nusxalab qo'yilgan) matnni tuzatadi."""
    text = (message.text or "").strip()
    name = f"matn_{config.now():%Y%m%d_%H%M%S}.txt"
    await process_file(message, "text", name, text=text)


# ---------------------------------------------------------------------
# 6. Asosiy jarayon: yuklab olish -> (OCR) -> Gemini -> Word -> baza
#    Har bir "qism" – rasm/PDF sahifasi yoki matnning ~6000 belgilik bo'lagi.
#    Limit qismlar soni bo'yicha hisoblanadi.
# ---------------------------------------------------------------------
async def process_file(message: Message, file_type: str, file_name: str,
                       file_id: str | None = None, text: str | None = None) -> None:
    u = message.from_user
    await database.save_user(u.id, u.username, u.full_name)
    status = await message.answer("⏳ Qabul qildim...")

    async with user_locks[u.id]:  # bir nechta fayl yuborilsa, navbat bilan ishlanadi
        try:
            await _process(message, status, file_type, file_name, file_id, text)
        except Exception:
            logging.exception("Faylni qayta ishlashda xato")
            msg = "❗ Xatolik yuz berdi. Birozdan keyin qayta urinib ko'ring."
            try:
                await status.edit_text(msg)
            except Exception:  # status xabari allaqachon o'chirilgan bo'lishi mumkin
                await message.answer(msg)


async def _process(message: Message, status: Message, file_type: str, file_name: str,
                   file_id: str | None, text: str | None) -> None:
    uid = message.from_user.id
    left, limit = await remaining_today(uid)
    if left <= 0:
        await status.edit_text(f"⛔ Bugungi limit tugadi ({limit} sahifa). Ertaga qayta urinib ko'ring.")
        return

    is_text = file_type in ("docx", "txt", "text")
    raws, fixeds, langs = [], [], set()
    failed = 0
    total = 1

    with tempfile.TemporaryDirectory() as tmp:
        # 1) Qismlarni tayyorlash
        if file_type == "text":
            units = chunks(text)
        else:
            await safe_edit(status, "⏳ Faylni o'qiyapman...")
            path = os.path.join(tmp, os.path.basename(file_name) or "file")
            await bot.download(file_id, destination=path)
            if file_type == "pdf":
                units, total = await asyncio.to_thread(pdf_to_images, path, tmp, max_pages=min(MAX_PDF_PAGES, left))
            elif file_type == "image":
                units = [path]
            else:
                reader = read_docx if file_type == "docx" else read_txt
                content = await asyncio.to_thread(reader, path)
                units = chunks(content) if content.strip() else []

        if is_text:
            total = len(units)
            units = units[:left]

        # 2) Har bir qism: (OCR) -> AI
        for i, unit in enumerate(units, 1):
            if len(units) > 1:
                await safe_edit(status, f"⏳ {'Qism' if is_text else 'Sahifa'} {i}/{len(units)} ishlanmoqda...")

            if is_text:
                raw, lang, image = unit, "matn", None
            else:
                if len(units) == 1:
                    await safe_edit(status, "⏳ Matnni ajratyapman...")
                async with ocr_slots:
                    raw, lang = await asyncio.to_thread(ocr_image, unit)
                image = unit
            if not raw.strip():
                continue

            if len(units) == 1:
                await safe_edit(status, "⏳ AI xatolarni tuzatyapti...")
            try:
                fixed = await correct_text(raw, image)
                if not fixed.strip():  # AI bo'sh javob qaytarsa
                    fixed, failed = raw, failed + 1
            except Exception:
                logging.exception("Gemini xatosi (qism %s)", i)
                fixed, failed = raw, failed + 1  # xato bo'lsa, asl matn qoladi

            raws.append(raw)
            fixeds.append(fixed)
            langs.add(lang)

    if not raws:
        await status.edit_text(
            "❗ Faylda matn topilmadi." if is_text else
            "❗ Matn topilmadi. Matnli sahifani aniqroq, yorug' joyda va tekis suratga olib, "
            "«fayl» sifatida qayta yuboring."
        )
        return

    raw_all = "\n\n".join(raws)
    fixed_all = "\n\n".join(fixeds)
    corrections, flagged = diff_stats(raw_all, fixed_all)

    ok_units = len(raws) - failed
    await database.add_usage(uid, ok_units)  # AI ishlamagan qism limitdan ayrilmaydi
    doc_id = await database.save_result(uid, file_name, file_type, len(raws), ",".join(sorted(langs)),
                                        raw_all, fixed_all, corrections, flagged, failed)

    await status.delete()
    kb = result_kb(doc_id)

    left_now, _ = await remaining_today(uid)
    unit_name = "Qismlar" if is_text else "Sahifalar"
    notes = [
        f"✅ Tayyor. {unit_name}: {len(raws)}",
        f"✏️ Tuzatilgan so'zlar: {corrections}",
        f"❓ Tekshirish kerak [?...?]: {flagged}",
        f"📄 Bugun qolgan limit: {left_now}",
    ]
    if total > len(units):
        what = "matn" if is_text else "PDF"
        notes.append(f"ℹ️ {what.capitalize()} {total} qismdan iborat, limit bo'yicha dastlabki {len(units)} tasi ishlandi.")
    if failed:
        notes.append(f"⚠️ {failed} ta qismda AI ishlamadi, ular asl matn bilan qoldi.")
    notes.append("⚠️ AI natijasini asl matn bilan solishtirib tekshiring.")

    docx_path = await asyncio.to_thread(create_docx, raw_all, fixed_all)
    if len(fixed_all) <= TEXT_IN_CHAT:
        await message.answer(fixed_all, reply_markup=kb)
    else:
        await message.answer("📄 Matn uzun, to'liq natija Word va TXT faylda.", reply_markup=kb)
    await message.answer_document(FSInputFile(docx_path), caption="\n".join(notes))


# ---------------------------------------------------------------------
# 7. Natija tugmalari: asl matn, TXT, Word (faqat hujjat egasiga)
# ---------------------------------------------------------------------
@dp.callback_query(F.data.startswith("r:"))
async def on_result_button(call: CallbackQuery) -> None:
    _, action, doc_id = call.data.split(":")
    doc = await database.get_document(int(doc_id), call.from_user.id)
    if not doc:
        await call.answer("Natija topilmadi.", show_alert=True)
        return
    await call.answer()

    if action == "raw":
        await send_long(call.message, "🔤 ASL MATN:", doc["raw_text"])
    elif action == "txt":
        data = doc["fixed_text"].encode("utf-8")
        await call.message.answer_document(BufferedInputFile(data, filename=f"scanfix_{doc['id']}.txt"))
    elif action == "doc":
        path = await asyncio.to_thread(create_docx, doc["raw_text"], doc["fixed_text"])
        try:
            await call.message.answer_document(FSInputFile(path), caption="📄 Word fayl")
        finally:
            os.remove(path)


# ---------------------------------------------------------------------
# 8. Tarix: hujjatni ochish va o'chirish
# ---------------------------------------------------------------------
@dp.callback_query(F.data.startswith("h:"))
async def on_history_button(call: CallbackQuery) -> None:
    _, action, doc_id = call.data.split(":")
    doc_id = int(doc_id)

    if action == "del":
        ok = await database.delete_document(doc_id, call.from_user.id)
        await call.answer("O'chirildi." if ok else "Natija topilmadi.", show_alert=not ok)
        if ok:
            await call.message.edit_text("🗑 Hujjat tarixdan o'chirildi.")
        return

    doc = await database.get_document(doc_id, call.from_user.id)
    if not doc:
        await call.answer("Natija topilmadi.", show_alert=True)
        return
    await call.answer()
    head = (f"📄 {doc['file_name']}\n🕒 {doc['created_at']} · {doc['pages']} sahifa\n"
            f"✏️ Tuzatishlar: {doc['corrections']} · ❓ Tekshirish kerak: {doc['flagged']}\n\n")
    body = doc["fixed_text"]
    if len(head) + len(body) > TEXT_IN_CHAT:
        body = body[: TEXT_IN_CHAT - len(head)] + " …\n\n(davomi faylda)"
    await call.message.answer(head + body, reply_markup=result_kb(doc_id, with_delete=True))


# ---------------------------------------------------------------------
# 9. ADMIN: statistika, limit, Excel hisobot, e'lon
# ---------------------------------------------------------------------
admin_only = F.from_user.id.in_(config.ADMIN_IDS)


@dp.message(F.text == BTN_STATS, admin_only)
async def admin_stats(message: Message) -> None:
    s = await database.stats()
    await message.answer(
        "📊 Statistika\n\n"
        f"👥 Foydalanuvchilar: {s['users']}\n"
        f"🟢 Bugun faol: {s['active_today']}\n"
        f"📄 Bugun ishlangan sahifalar: {s['pages_today']}\n\n"
        f"🗂 Jami hujjatlar: {s['documents']} (rasm: {s['images']}, PDF: {s['pdfs']}, Word/matn: {s['texts']})\n"
        f"📑 Jami sahifa/qismlar: {s['pages_total']}\n"
        f"✏️ Tuzatilgan so'zlar: {s['corrections']}\n"
        f"❓ Ishonchsiz joylar: {s['flagged']}\n"
        f"⚠️ AI ishlamagan sahifalar: {s['failed']}\n\n"
        f"⚙️ Kunlik limit: {await database.get_limit()} sahifa"
    )


@dp.message(F.text == BTN_LIMIT, admin_only)
async def admin_limit(message: Message, state: FSMContext) -> None:
    await state.set_state(AdminStates.limit)
    await message.answer(
        f"Hozirgi kunlik limit: {await database.get_limit()} sahifa.\nYangi qiymatni yozing (1–200):",
        reply_markup=CANCEL_KB,
    )


@dp.message(AdminStates.limit)
async def admin_limit_save(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    if not text.isdigit() or not 1 <= int(text) <= 200:
        await message.answer("❗ 1 dan 200 gacha son yozing:")
        return
    await database.set_limit(int(text))
    await state.clear()
    await message.answer(f"✅ Kunlik limit: {text} sahifa.", reply_markup=main_menu(message.from_user.id))


@dp.message(F.text == BTN_EXCEL, admin_only)
async def admin_excel(message: Message) -> None:
    docs, days = await database.export_rows()
    if not docs:
        await message.answer("Hisobot uchun ma'lumot hali yo'q.")
        return
    data = await asyncio.to_thread(build_excel, docs, days)
    name = f"scanfix_hisobot_{config.now():%Y%m%d}.xlsx"
    await message.answer_document(BufferedInputFile(data, filename=name), caption=f"📥 Jami hujjatlar: {len(docs)}")


@dp.message(F.text == BTN_BROADCAST, admin_only)
async def admin_broadcast(message: Message, state: FSMContext) -> None:
    await state.set_state(AdminStates.broadcast)
    await message.answer("Barcha foydalanuvchilarga yuboriladigan e'lon matnini yozing:", reply_markup=CANCEL_KB)


@dp.message(AdminStates.broadcast)
async def admin_broadcast_send(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    if len(text) < 3:
        await message.answer("❗ E'lon matnini yozing (kamida 3 belgi):")
        return
    await state.clear()
    sent = 0
    for uid in await database.all_user_ids():
        try:
            await bot.send_message(uid, f"📢 {text}")
            sent += 1
        except Exception:  # foydalanuvchi botni bloklagan bo'lishi mumkin
            pass
        await asyncio.sleep(0.05)  # Telegram cheklovidan oshmaslik uchun
    await message.answer(f"✅ E'lon {sent} ta foydalanuvchiga yuborildi.", reply_markup=main_menu(message.from_user.id))


# ---------------------------------------------------------------------
# 10. Boshqa xabarlar
# ---------------------------------------------------------------------
def has_letters(text: str) -> bool:
    """Kamida bitta harf bo'lsa, matn tuzatishga yuboriladi (faqat emoji yoki raqam bo'lsa – yo'q)."""
    return any(ch.isalpha() for ch in text)


ALL_BUTTONS = {BTN_SCAN, BTN_HISTORY, BTN_HELP, BTN_STATS, BTN_LIMIT, BTN_EXCEL, BTN_BROADCAST, BTN_CANCEL}


@dp.message(F.text, ~F.text.startswith("/"), ~F.text.in_(ALL_BUTTONS), F.text.func(has_letters))
async def text_message(message: Message) -> None:
    await on_text(message)


@dp.message()
async def fallback(message: Message) -> None:
    await message.answer(
        "Kitob sahifasining rasmi, PDF, Word fayl yoki tuzatiladigan matnni yuboring, yoki menyudan tanlang 👇",
        reply_markup=main_menu(message.from_user.id),
    )


# ---------------------------------------------------------------------
# 11. Avtomatika (har daqiqa tekshiriladi, Toshkent vaqti)
#     Har kuni 20:00 — adminlarga kun xulosasi
#     Dushanba 10:00 — barcha foydalanuvchilarga haftalik maslahat
#     Har 6 soatda — 7 kundan eski Word fayllarni o'chirish
#     Kunlik limit sana bo'yicha hisoblanadi, shuning uchun har kuni o'zi yangilanadi
# ---------------------------------------------------------------------
async def daily_summary() -> None:
    s = await database.stats()
    for admin in config.ADMIN_IDS:
        try:
            await bot.send_message(
                admin,
                f"🌙 Kun xulosasi: {s['active_today']} ta faol foydalanuvchi, "
                f"{s['pages_today']} ta sahifa ishlandi. Jami foydalanuvchilar: {s['users']}.",
            )
        except Exception:
            logging.exception("Adminga xulosa yuborilmadi")


async def weekly_tip() -> None:
    tip = random.choice(TIPS)
    for uid in await database.all_user_ids():
        try:
            await bot.send_message(uid, f"💡 Haftalik maslahat\n\n{tip}")
        except Exception:
            pass
        await asyncio.sleep(0.05)


async def scheduler() -> None:
    while True:
        t = config.now()
        hm = t.strftime("%H:%M")
        try:
            if hm == "20:00":
                await daily_summary()
            if t.weekday() == 0 and hm == "10:00":
                await weekly_tip()
            if t.minute == 0 and t.hour % 6 == 0:
                removed = await asyncio.to_thread(cleanup_old)
                if removed:
                    logging.info("%s ta eski Word fayl o'chirildi", removed)
        except Exception:
            logging.exception("Avtomatika xatosi")
        await asyncio.sleep(60 - config.now().second)


# ---------------------------------------------------------------------
# 12. Ishga tushirish
# ---------------------------------------------------------------------
async def main() -> None:
    await database.init_db()
    await asyncio.to_thread(cleanup_old)
    if not config.ADMIN_IDS:
        logging.warning(".env faylida ADMIN_IDS yo'q: admin menyusi hech kimga ko'rinmaydi")
    task = asyncio.create_task(scheduler())
    try:
        await dp.start_polling(bot)
    finally:
        task.cancel()


if __name__ == "__main__":
    asyncio.run(main())
