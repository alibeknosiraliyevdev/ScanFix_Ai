# ScanFix AI — Telegram bot

Kitob sahifasining rasmi yoki PDF skanidan matnni ajratib oladigan va undagi OCR, imlo hamda tinish belgilari xatolarini sunʼiy intellekt (Google Gemini) yordamida tuzatadigan Telegram bot. Tayyor matnni ham tuzatadi: Word (.docx), .txt fayl yoki Telegram’da yozilgan matn. Natija tahrirlanadigan Word fayl koʻrinishida beriladi: AI tuzatgan soʻzlar **sariq**, AI ishonch hosil qilolmagan joylar esa **qizil** `[?...?]` bilan ajratiladi.

- Bot: [@ScanFixAI_bot](https://t.me/ScanFixAI_bot)
- Muallif: **Normurodova Zarina**,  2026-yil

## Imkoniyatlar

| Rol           | Imkoniyat                                                                                                                                                                                                                                                                                                                                       |
| ------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Foydalanuvchi | Rasm (JPG, PNG, WEBP) yoki PDF (20 sahifagacha, 20 MB gacha) yuborish; Word (.docx), .txt fayl yoki Telegram’da yozilgan matnni tuzattirish; lotin/kirill yozuvini avtomatik aniqlash; AI bilan tuzatilgan matn; rangli Word, TXT va asl OCR matni; tarix (oxirgi 10 ta hujjat: ochish, qayta olish, oʻchirish); yordam va bugun qolgan limit |
| Admin         | Statistika, kunlik limitni oʻzgartirish (1–200 sahifa), Excel hisobot (2 varaq), barcha foydalanuvchilarga eʼlon                                                                                                                                                                                                                             |
| Avtomatik     | Har kuni 20:00 da adminga kun xulosasi; dushanba 10:00 da hammaga haftalik maslahat; har 6 soatda 7 kundan eski Word fayllarni oʻchirish; kunlik limit har kuni oʻzi yangilanadi                                                                                                                                                              |

## Qanday ishlaydi

```
Rasm / PDF ──► PyMuPDF (PDF → 250 dpi sahifa rasmlari)
           ──► Pillow (burish, kulrang, kattalashtirish, kontrast)
           ──► Tesseract OCR (yozuvni aniqlash: uzb+eng yoki uzb_cyrl+rus)
           ──► Gemini AI (sahifa rasmi + OCR matni → tuzatilgan matn)
           ──► difflib (nima oʻzgarganini topish)
           ──► Word / TXT fayl ──► SQLite baza
```

Word (.docx), .txt fayl yoki Telegram’da yozilgan matn uchun OCR kerak emas: matn ~6000 belgilik qismlarga boʻlinadi va toʻgʻridan-toʻgʻri Gemini’ga yuboriladi:

```
Word / TXT / matn ──► matnni oʻqish (abzatslar va jadvallar tartibi bilan)
                  ──► Gemini AI (qismlab) ──► difflib ──► Word / TXT fayl ──► SQLite
```

AI’ga OCR matni bilan birga sahifaning rasmi ham yuboriladi. Shuning uchun OCR buzib oʻqigan soʻzlarni (masalan, lotin sahifadagi «Документ» kabi kirill soʻzlarni) model rasmga qarab tiklaydi. AI ishlamay qolsa, sahifa asl OCR matni bilan qoladi va bu sahifa limitdan ayrilmaydi.

## Talablar

| Nima                                                                               | Qayerdan                                                             |
| ---------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| Python 3.10 yoki undan yangi                                                       | [python.org](https://www.python.org/downloads/)                       |
| Tesseract OCR 5 va til paketlari: `uzb`, `uzb_cyrl`, `rus`, `eng`, `osd` | Windows: [UB-Mannheim](https://github.com/UB-Mannheim/tesseract/wiki) |
| Telegram bot tokeni                                                                | Telegram’da [@BotFather](https://t.me/BotFather)                     |
| Google Gemini API kaliti                                                           | [aistudio.google.com](https://aistudio.google.com) → Get API key     |
| Internet                                                                           | Telegram va Gemini bilan aloqa uchun                                 |

## Oʻrnatish (Windows)

**1. Python.** [python.org](https://www.python.org/downloads/) dan yuklab oling. Oʻrnatishning birinchi oynasida **«Add python.exe to PATH»** belgisini qoʻying. Tekshirish:

```powershell
python --version
```

**2. Tesseract OCR.** [UB-Mannheim](https://github.com/UB-Mannheim/tesseract/wiki) sahifasidan `tesseract-ocr-w64-setup-...exe` faylini yuklab oling. Oʻrnatishda **«Additional language data (download)»** boʻlimini ochib, quyidagilarni belgilang:

- Uzbek
- Uzbek (Cyrillic)
- Russian

(`eng` va `osd` avtomatik oʻrnatiladi.) Standart oʻrnatish joyi: `C:\Program Files\Tesseract-OCR\`. Tekshirish:

```powershell
& "C:\Program Files\Tesseract-OCR\tesseract.exe" --list-langs
```

Roʻyxatda `uzb`, `uzb_cyrl`, `rus`, `eng`, `osd` boʻlishi kerak.

**3. Loyihani yuklab olish.**

```powershell
git clone https://github.com/alibeknosiraliyevdev/ScanFix_Ai.git
cd ScanFix_Ai
```

Git boʻlmasa: GitHub sahifasida **Code → Download ZIP**, soʻng arxivni oching.

**4. Virtual muhit va kutubxonalar.**

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

PowerShell `activate` buyrugʻini bloklasa, bir marta shuni bajaring va qayta urinib koʻring:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## Oʻrnatish (Linux)

```bash
sudo apt update
sudo apt install -y python3 python3-venv git tesseract-ocr \
     tesseract-ocr-uzb tesseract-ocr-uzb-cyrl tesseract-ocr-rus tesseract-ocr-eng tesseract-ocr-osd
git clone https://github.com/alibeknosiraliyevdev/ScanFix_Ai.git
cd ScanFix_Ai
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Linux’da `.env` faylidagi `TESSERACT_CMD` qatorini boʻsh qoldiring.

## Sozlash: .env fayli

Loyiha papkasida `.env.example` faylidan nusxa olib, uni **`.env`** deb nomlang:

```powershell
copy .env.example .env      # Linux: cp .env.example .env
```

Soʻng `.env` faylini oching va toʻldiring:

```env
BOT_TOKEN=1234567890:AAH...
GEMINI_API_KEY=AIza...
GEMINI_MODEL=gemini-3.5-flash-lite
ADMIN_IDS=123456789
DAILY_LIMIT=20
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
OCR_LANG_SETS=uzb+eng,uzb_cyrl+rus
```

| Kalit              | Nima yoziladi                                                                  | Majburiymi                                               |
| ------------------ | ------------------------------------------------------------------------------ | -------------------------------------------------------- |
| `BOT_TOKEN`      | @BotFather bergan token                                                        | Ha                                                       |
| `GEMINI_API_KEY` | Google AI Studio’dagi API kaliti                                              | Ha                                                       |
| `GEMINI_MODEL`   | Gemini model nomi. 404 xatosi chiqsa, AI Studio’da mavjud model nomini yozing | Yoʻq (standart: `gemini-3.5-flash-lite`)              |
| `ADMIN_IDS`      | Adminning Telegram ID raqami; bir nechta boʻlsa vergul bilan: `111,222`     | Yoʻq (boʻlmasa admin menyusi hech kimga chiqmaydi)     |
| `DAILY_LIMIT`    | Bir foydalanuvchiga kuniga nechta sahifa                                       | Yoʻq (standart: 20; admin bot ichida oʻzgartira oladi) |
| `TESSERACT_CMD`  | `tesseract.exe` toʻliq yoʻli (Windows)                                     | Windows’da ha, Linux’da yoʻq                          |
| `OCR_LANG_SETS`  | Lotin va kirill til toʻplamlari, vergul bilan                                 | Yoʻq                                                    |

Qoidalar: `=` atrofida boʻsh joy qoʻymang, qiymatlarni qoʻshtirnoqqa olmang.

> **`.env` faylini hech qachon GitHub’ga yuklamang va hech kimga yubormang.** Unda bot tokeni va API kaliti bor. U `.gitignore` orqali avtomatik chetlab oʻtiladi. Token tasodifan oshkor boʻlsa, @BotFather’da `/revoke` bilan yangisini oling.

## Ishga tushirish

```powershell
.venv\Scripts\activate        # Linux: source .venv/bin/activate
python bot.py
```

Muvaffaqiyatli ishga tushganda terminalda shunday yozuv chiqadi:

```
INFO:aiogram.dispatcher:Run polling for bot @ScanFixAI_bot id=... - 'ScanFix AI'
```

- Terminal oynasini **yopmang**: bot shu oyna ichida ishlaydi.
- Toʻxtatish: **Ctrl+C**.
- Birinchi ishga tushirishda `data/scanfix.db` bazasi avtomatik yaratiladi.

### Modullarni alohida sinash

Telegram’siz, bitta rasm yoki PDF ustida:

```powershell
python ocr.py test.jpg        # faqat OCR natijasi
python gemini.py test.jpg     # OCR + AI: asl va tuzatilgan matn
python document.py test.jpg   # Word fayl yaratadi (data/docx/)
python database.py            # baza sinovi
```

## Admin huquqini yoqish

Admin bot ichida emas, `.env` faylida tayinlanadi.

1. Telegram’da [@userinfobot](https://t.me/userinfobot) ga istalgan xabar yozing: u sizning **ID** raqamingizni yuboradi (masalan, `123456789`).
2. `.env` faylida yozing: `ADMIN_IDS=123456789`
3. Botni toʻxtatib (Ctrl+C), qayta ishga tushiring: `.env` faqat ishga tushishda oʻqiladi.
4. Botda **/start** yuboring. Pastdagi menyuda qoʻshimcha tugmalar paydo boʻladi va javobda «👑 Siz adminsiz» yoziladi.

| Admin tugmasi    | Nima qiladi                                                                                                                       |
| ---------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| 📊 Statistika    | Foydalanuvchilar soni, bugun faollar, bugungi va jami sahifalar, tuzatilgan soʻzlar, ishonchsiz joylar, AI xatolari, joriy limit |
| ⚙️ Limit       | Kunlik limitni oʻzgartirish: 1 dan 200 gacha son yoziladi                                                                        |
| 📥 Excel hisobot | `.xlsx` fayl: «Hujjatlar» va «Kunlar» varaqlari                                                                             |
| 📢 Eʼlon        | Yozilgan xabarni barcha foydalanuvchilarga yuboradi                                                                               |
| ❌ Bekor qilish  | Limit yoki eʼlon kiritishni toʻxtatib, menyuga qaytadi                                                                          |

Ishga tushirishda terminalda `.env faylida ADMIN_IDS yo'q` ogohlantirishi chiqsa, qator notoʻgʻri yozilgan yoki `.env` boshqa papkada turibdi.

## Botdan foydalanish

1. Botni oching va **/start** bosing.
2. Kitob sahifasini **tekis, yorugʻ joyda, soyasiz** suratga oling.
3. Rasmni oddiy rasm sifatida emas, **fayl sifatida** yuboring (📎 → Fayl). Aks holda Telegram rasmni siqadi va OCR aniqligi pasayadi. PDF’ni toʻgʻridan-toʻgʻri yuborish mumkin.
4. Bot holatni yangilab turadi («Matnni ajratyapman…», «Sahifa 2/4…»), soʻng quyidagilarni yuboradi:
   - tuzatilgan matn (uzun boʻlsa, faqat faylda);
   - Word fayl va xulosa: sahifalar, tuzatilgan soʻzlar, tekshirish kerak boʻlgan joylar, qolgan limit.
5. Word faylda: **sariq** – AI tuzatgan soʻz, **qizil `[?...?]`** – asl sahifa bilan solishtirish kerak boʻlgan joy. Ikkinchi sahifada asl OCR matni turadi.

**Tayyor matnni tuzatish.** Matn allaqachon elektron koʻrinishda boʻlsa, rasm shart emas:

- **Word (.docx)** yoki **.txt** faylni yuboring. Eski `.doc` formati qabul qilinmaydi: uni Word’da «.docx» qilib saqlang.
- Yoki matnni toʻgʻridan-toʻgʻri botga **yozing / nusxalab qoʻying** (kamida 15 belgi; Telegram bitta xabarda 4096 belgigacha ruxsat beradi, uzun matn uchun faylni yuboring).

Natija xuddi shunday keladi: tuzatilgan matn, rangli Word fayl va xulosa. Uzun matn qismlarga boʻlinadi, limit qismlar soni boʻyicha hisoblanadi.

| Tugma            | Nima qiladi                                                                   |
| ---------------- | ----------------------------------------------------------------------------- |
| 📷 Skan yuborish | Qanday suratga olish va nima yuborish mumkinligi (rasm, PDF, Word, TXT, matn) |
| 🗂 Tarix         | Oxirgi 10 ta hujjat: bosib ochish, Word/TXT olish, oʻchirish                 |
| ℹ️ Yordam      | Bot qanday ishlashi va bugun qolgan limit                                     |
| 🔤 Asl matn      | AI tuzatishidan oldingi OCR matni                                             |
| 📝 TXT / 📄 Word | Tuzatilgan matn `.txt` yoki rangli `.docx` koʻrinishida                  |
| 🗑 Oʻchirish    | Hujjatni tarixdan oʻchiradi                                                  |

Buyruqlar: `/start`, `/history`, `/help`.

## Boshqa kompyuterga koʻchirish

1. Yangi kompyuterda [Oʻrnatish](#ornatish-windows) boʻlimidagi 1–4-qadamlarni bajaring.
2. **`.env` faylini qoʻlda koʻchiring** (fleshka yoki shaxsiy xabar orqali): u GitHub’da yoʻq.
3. `.env` dagi `TESSERACT_CMD` yoʻli yangi kompyuterga mosligini tekshiring.
4. Eski tarix va statistika kerak boʻlsa, **`data` papkasini** ham koʻchiring. Koʻchirmasangiz, bot boʻsh baza bilan boshlanadi.
5. **Eski kompyuterda botni toʻxtating**, keyin yangisida `python bot.py` bilan ishga tushiring.

> Bot bir vaqtda **faqat bitta joyda** ishlashi mumkin. Ikki kompyuterda (yoki ikkita terminalda) bir xil token bilan ishga tushirilsa, `TelegramConflictError` xatosi chiqadi va xabarlarning bir qismiga eski nusxa javob beradi.

Kompyuter oʻchiq boʻlganda ham bot ishlashi kerak boʻlsa, uni serverga (VPS) joylash kerak: Linux uchun oʻrnatish qadamlari xuddi yuqoridagidek, botni esa `systemd` xizmati sifatida ishga tushirish mumkin.

## Loyiha tuzilmasi

```
ScanFix_Ai/
├── bot.py            # Telegram: menyu, fayl qabul qilish, asosiy jarayon, tarix, admin, avtomatika
├── ocr.py            # rasmni tayyorlash, yozuvni aniqlash, Tesseract, PDF → rasm
├── gemini.py         # tizim prompti, correct_text(), qayta urinish
├── document.py       # Word/TXT faylni oʻqish, tuzatishlarni topish (difflib), rangli Word fayl
├── database.py       # SQLite: 5 ta jadval, limit, statistika
├── report.py         # admin uchun Excel hisobot
├── config.py         # .env dan sozlamalar, Toshkent vaqti (UTC+5)
├── requirements.txt  # Python kutubxonalari
├── .env.example      # sozlamalar namunasi
└── data/             # scanfix.db va vaqtinchalik Word fayllar (GitHub’ga yuklanmaydi)
```

`bot.py` 12 ta raqamlangan boʻlimdan iborat: sozlamalar, tugmalar, yordamchi funksiyalar, /start va menyu, fayl qabul qilish, asosiy jarayon, natija tugmalari, tarix, admin, boshqa xabarlar, avtomatika, ishga tushirish.

| Kutubxona     | Vazifasi                            |
| ------------- | ----------------------------------- |
| aiogram 3     | Asinxron Telegram bot               |
| pytesseract   | Tesseract OCR bilan ishlash         |
| PyMuPDF       | PDF sahifalarini rasmga aylantirish |
| Pillow        | Rasmni tayyorlash                   |
| google-genai  | Gemini API                          |
| python-docx   | Word fayl                           |
| aiosqlite     | SQLite baza (asinxron)              |
| openpyxl      | Excel hisobot                       |
| python-dotenv | `.env` faylini oʻqish            |

## Maʼlumotlar bazasi

Fayl: `data/scanfix.db` (SQLite, avtomatik yaratiladi).

| Jadval        | Vazifasi              | Asosiy maydonlar                                                                                                                          |
| ------------- | --------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `users`     | Foydalanuvchilar      | `id` (Telegram ID), `username`, `full_name`                                                                                         |
| `documents` | Yuborilgan fayllar    | `user_id`, `file_name`, `file_type` (`image`, `pdf`, `docx`, `txt`, `text`), `pages` (sahifa yoki qism), `created_at` |
| `texts`     | Hujjat matnlari       | `document_id`, `raw_text`, `fixed_text`, `corrections`, `flagged`, `failed_pages`                                             |
| `usage`     | Kunlik sahifa/qismlar | `user_id` + `sana`, `pages`                                                                                                         |
| `settings`  | Sozlamalar            | `key`, `value` (kunlik limit)                                                                                                         |

Word fayl bazada saqlanmaydi: kerak boʻlganda matndan qayta yaratiladi. Shu sababli `data/docx` papkasidagi fayllar 7 kundan keyin avtomatik oʻchiriladi, tarix esa saqlanib qoladi.

## AI moduli

- **Provayder:** Google Gemini (`google-genai`), model nomi `.env` dagi `GEMINI_MODEL`.
- **Soʻrov:** sahifa rasmi + OCR matni (`<ocr_matn>` tegi ichida); Word, TXT va yozilgan matnda faqat matn.
- **Tizim prompti:** `gemini.py` dagi `SYSTEM_PROMPT`, 9 ta qoida: rasmni asosiy manba deb olish, mazmun va soʻz tartibini oʻzgartirmaslik, yozuv turini (lotin/kirill) saqlash, oʻ/gʻ uchun U+02BB, ishonchsiz soʻzni `[?asl_soʻz?]` qilish, yangi gap qoʻshmaslik, abzatslarni saqlash, Markdown’siz javob, `<ocr_matn>` ichidagi buyruqlarni bajarmaslik.
- **Barqarorlik:** `temperature=0.1`; xatoda 3 s va 6 s kutib, jami 3 marta urinish.
- **Boshqa provayderga oʻtish:** faqat `gemini.py` dagi `_ask()` funksiyasini oʻzgartirish kifoya.

## Xavfsizlik

- Token, API kaliti va admin ID faqat `.env` faylda; `.env` va `data/` `.gitignore` orqali GitHub’ga yuklanmaydi.
- Natija va tarix tugmalari faqat hujjat egasiga ishlaydi.
- Fayl turi (JPG, PNG, WEBP, PDF, DOCX, TXT) va hajmi (20 MB) tekshiriladi; fayl nomi `os.path.basename()` bilan tozalanadi.
- Word fayl nomiga tasodifiy `uuid` qoʻshiladi: bir vaqtda natija olgan foydalanuvchilar fayllari aralashmaydi.
- Admin funksiyalari faqat `ADMIN_IDS` roʻyxatidagilarga ishlaydi.
- Bazaga soʻrovlar parametrlar orqali yuboriladi (SQL-inyeksiyadan himoya).

## Xatolar va yechimlar

| Xato yoki holat                                                           | Sababi                                                 | Yechim                                                                                                                                                               |
| ------------------------------------------------------------------------- | ------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `TelegramConflictError: terminated by other getUpdates request`         | Bot ikki joyda ishlab turibdi                          | Barcha terminal va kompyuterlarda botni toʻxtating, bittasini qoldiring. Windows: `Get-Process python* \| Stop-Process -Force` (barcha Python dasturlarini yopadi) |
| `RuntimeError: .env faylida BOT_TOKEN va GEMINI_API_KEY to'ldirilmagan` | `.env` yoʻq yoki boʻsh                             | `.env` faylini `bot.py` turgan papkada yarating va toʻldiring                                                                                                   |
| `TelegramUnauthorizedError`                                             | Token notoʻgʻri                                      | @BotFather’dan tokenni qayta nusxalang                                                                                                                              |
| `TesseractNotFoundError`                                                | Tesseract oʻrnatilmagan yoki yoʻli notoʻgʻri       | Tesseract’ni oʻrnating, `.env` da `TESSERACT_CMD` toʻliq yoʻlini yozing                                                                                      |
| `Failed loading language 'uzb'`                                         | Til paketi oʻrnatilmagan                              | Tesseract’ni qayta oʻrnatib, Uzbek, Uzbek (Cyrillic), Russian tillarini belgilang                                                                                  |
| Gemini `404 … not found`                                               | Model nomi eskirgan                                    | AI Studio’da mavjud model nomini `.env` dagi `GEMINI_MODEL` ga yozing                                                                                           |
| Gemini `429` yoki «imlo tekshiruvi ishlamadi»                         | Bepul tarif limiti yoki vaqtinchalik xato              | Bir daqiqa kutib qayta yuboring; bot oʻzi 3 marta urinadi                                                                                                           |
| Admin tugmalari chiqmaydi                                                 | `ADMIN_IDS` yoʻq yoki bot qayta ishga tushirilmagan | [Admin huquqini yoqish](#admin-huquqini-yoqish) boʻlimiga qarang, soʻng /start                                                                                      |
| «Faylda matn topilmadi» (Word/TXT)                                      | Fayl boʻsh yoki matn rasm koʻrinishida               | Matnli sahifani rasm yoki PDF sifatida yuboring                                                                                                                      |
| «Matn topilmadi»                                                        | Rasm xira, qiyshiq yoki matnsiz                        | Sahifani tekis, yorugʻ joyda suratga olib, fayl sifatida yuboring                                                                                                   |
| `activate` buyrugʻi ishlamaydi (PowerShell)                            | Skript ishga tushirish taqiqlangan                     | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`                                                                                                              |

Biror narsa ishlamasa, terminaldagi xato matnining oxirgi qatorlariga qarang: bot har bir xatoni toʻliq yozib boradi.

## Cheklovlar

- AI natijasi tekshirish uchun beriladi: `[?...?]` joylarni asl sahifa bilan solishtiring.
- Qoʻlyozma matnni ishonchli oʻqimaydi; jadval, rasm va formulalar tuzilishi saqlanmaydi (faqat matn).
- Matnni tarjima qilmaydi va lotin–kirill oʻgirmaydi; kitobdagi eski imlo oʻzgartirilmaydi.
- Bitta PDF’dan koʻpi bilan 20 sahifa ishlanadi.
- Word fayldan faqat matn olinadi: rasm, formatlash (qalin, shrift) va sarlavha uslublari natijaga koʻchmaydi; eski `.doc` formati qabul qilinmaydi.
- Bot ishlashi uchun u ishga tushirilgan kompyuter yoqiq va internetga ulangan boʻlishi kerak.

## Muallif

**Normurodova Zarina**, AFF-1-2026-Nosh-guruh talabasi, Alisher Navoiy nomidagi Toshkent davlat o'zbek tili va adabiyoti universiteti, 2026-yil.
Ilmiy rahbar: Rizvanov Q.Q
