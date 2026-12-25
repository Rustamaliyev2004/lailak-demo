"""English text on the left, Uzbek text on the right. Edit the right side only.

Words in {braces} are filled in by the program, so they must stay as they are.
"""
UZ = {
    # ---- Findings ----
    "The STIR is the same": "STIR bir xil",
    "Matched by name only, because a STIR is missing": "STIR yo'qligi uchun faqat nomi bo'yicha solishtirildi",
    " It was already used in {where}.": " U avval ham taqdim etilgan: {where}.",
    "Invoice {number} from {names} appears more than once. {basis}.{place} Verify whether this is a duplicate or a documented split.":
        "{names}: {number}-raqamli hisob-faktura bir martadan ortiq uchraydi. {basis}.{place} Bu takroriy nusxami yoki hujjat bilan tasdiqlangan bo'lib to'lashmi, aniqlang.",
    "{names}: invoices {number} and {other} have the same amount ({amount}) and close dates or numbers. {basis}.{place} They may be two real deliveries. Ask for proof of both.":
        "{names}: {number} va {other}-raqamli hisob-fakturalarning summasi bir xil ({amount}), sanasi yoki raqami ham yaqin. {basis}.{place} Bular ikkita haqiqiy yetkazib berish bo'lishi mumkin. Har biri uchun tasdiqlovchi hujjat so'rang.",
    "Invoice {number} from {supplier} appears with two different tax IDs: {tin} and {other}. Check both numbers on the source pages.":
        "{supplier}: {number}-raqamli hisob-fakturada ikki xil STIR ko'rsatilgan: {tin} va {other}. Ikkala raqamni hujjatdan tekshiring.",
    "STIR {tin} appears with two different names: {supplier} and {other}. Check which one is correct.":
        "STIR {tin} ikki xil nom bilan uchraydi: {supplier} va {other}. Qaysi biri to'g'riligini tekshiring.",
    "A tax ID does not have 9 or 14 digits: {value}. Check it on the source page.": "STIR 9 yoki 14 xonali emas: {value}. Uni hujjatdan tekshiring.",
    "The buyer on invoice {number} has STIR {tin}. This is neither the borrower nor the contractor in the request.":
        "{number}-raqamli hisob-fakturada xaridorning STIRi {tin}. Bu so'rovdagi qarz oluvchi ham, pudratchi ham emas.",
    "Verify extracted fields: {fields}": "Quyidagi ma'lumotlarni hujjatdan tekshiring: {fields}",
    "Document type was not recognised. Human classification is required.": "Hujjat turi aniqlanmadi. Uni xodim o'zi belgilashi kerak.",
    "No funding request was recognised. Add the request before comparing totals.": "Mablag' so'rovi topilmadi. Summalarni solishtirish uchun so'rovni qo'shing.",
    "Multiple funding requests were supplied; choose one request for this review.": "Bir nechta mablag' so'rovi yuklangan. Bitta tekshiruv uchun bittasini tanlang.",
    "No supporting invoice was recognised.": "Birorta hisob-faktura topilmadi.",
    "The documents name different projects: {projects}": "Hujjatlarda turli loyihalar ko'rsatilgan: {projects}",
    "Mixed currencies: totals were not compared. Supply a documented conversion.": "Valyutalar har xil, shuning uchun summalar solishtirilmadi. Qo'llangan kursni tasdiqlovchi hujjatni qo'shing.",
    "A listed amount is zero or negative. Confirm credit-note treatment.": "Hisob-fakturalardan birida summa nolga teng yoki manfiy. Bu qaytarish yoki tuzatish hujjatimi, aniqlang.",
    "Requested {requested}; listed support {total}; difference {gap} {currency}. Partial financing may explain the difference; confirm it.":
        "So'ralgan summa: {requested}. Hisob-fakturalar jami: {total}. Farq: {gap} {currency}. Sababi qisman moliyalashtirish bo'lishi mumkin. Buni aniqlang.",
    "The bank project file is for {file_id}, but the documents name {projects}. Status and budget were not checked.":
        "Bankdagi loyiha fayli {file_id} uchun, hujjatlarda esa {projects} ko'rsatilgan. Obyekt holati va budjet tekshirilmadi.",
    "The project record shows this site as {status} ({local}), {seen}. Ask for the reason before paying.":
        "Loyiha ma'lumotida obyekt holati: \"{local}\" ({seen}). To'lovdan oldin sababini so'rang.",
    "The request names {asked}, but the project record names {on_record}.": "So'rovda pudratchi {asked}, loyiha ma'lumotida esa {on_record}.",
    "The recorded deadline was {date}, and it has passed. Ask for the new deadline.": "Loyiha muddati {date} kuni tugagan. Yangi muddatni so'rang.",
    "{line}: earlier payments and this request total {total}. The budget is {budget}, so the line is over by {over}.":
        "{line}: avvalgi to'lovlar va ushbu so'rov jami {total}. Budjet {budget}, ya'ni {over} ortiq.",
    "{line}: this payment would bring the line to {share} of its budget. The last inspection measured {inspected} of the work.":
        "{line}: bu to'lov bilan budjetning {share} qismi to'langan bo'ladi. Oxirgi tekshiruvda ishning {inspected} qismi bajarilgan.",
    "The budget lines for this request add up to {rows}. The request document says {requested}. Correct the project file, or ask how the amount is split.":
        "Ushbu so'rov bo'yicha budjet qatorlari jami {rows}. So'rov hujjatida {requested} yozilgan. Loyiha faylini to'g'rilang yoki summa qanday taqsimlanganini so'rang.",
    "The request says {stated} was paid earlier. The bank's file says {recorded}. The difference is {gap}.":
        "So'rovda avval {stated} to'langan deyilgan. Bank ma'lumotida {recorded}. Farq: {gap}.",
    "After this payment {available} would be left. The remaining work is estimated at {needed}. The project would be short by {short}.":
        "Bu to'lovdan keyin {available} qoladi. Qolgan ishlar {needed} deb baholangan. Loyihaga {short} yetmaydi.",
    "{detail} Ask for an updated schedule.": "{detail} Yangilangan ish jadvalini so'rang.",
    "The contractor's state rating is {rating} ({date}). The bank's minimum is {minimum}.{before} Ask about this before paying.":
        "Pudratchining davlat reytingi {rating} ({date}). Bank talabi kamida {minimum}.{before} To'lovdan oldin buni aniqlang.",
    " It last met the minimum on {date}, with {rating}.": " Oxirgi marta {date} kuni talabga mos edi: {rating}.",
    "The contractor's state rating fell from {old} ({old_date}) to {rating} ({date}).{note}": "Pudratchining davlat reytingi pasaygan: {old} ({old_date}) edi, {rating} ({date}) bo'ldi.{note}",
    " It still meets the bank's minimum, {minimum}.": " Hozircha bank talabiga mos: kamida {minimum}.",
    "The state rating has no company with STIR {tin}. The bank's minimum is {minimum}. Check the number, or ask for proof of the rating.":
        "Davlat reytingida STIR {tin} bo'lgan kompaniya yo'q. Bank talabi kamida {minimum}. Raqamni tekshiring yoki reytingni tasdiqlovchi hujjat so'rang.",
    "The contractor is on the state register of bad-faith contractors{until}. Decide under the bank's own rules before paying.":
        "Pudratchi davlatning insofsiz ijrochilar reyestrida turibdi{until}. To'lovdan oldin bank qoidalari bo'yicha qaror qiling.",
    " until {date}": " ({date} gacha)",
    # ---- Titles of findings ----
    "Repeated invoice": "Takroriy hisob-faktura", "Possible repeat": "Takror bo'lishi mumkin", "Two tax IDs for one invoice": "Bitta hisob-fakturada ikki xil STIR",
    "One tax ID, two company names": "Bitta STIR, ikki xil nom", "Tax ID looks wrong": "STIR noto'g'ri ko'rinadi", "Another company is the buyer": "Xaridor boshqa kompaniya",
    "Site is not active": "Obyektda ish to'xtagan", "Different contractor": "Pudratchi boshqa", "Deadline has passed": "Muddat o'tgan",
    "Budget line is over its limit": "Budjet qatori limitdan oshgan", "Payment is ahead of the work": "To'lov bajarilgan ishdan oldinda",
    "Budget lines do not match the request": "Budjet qatorlari so'rovga mos emas", "Earlier payments do not match": "Avvalgi to'lovlar mos emas",
    "Not enough money left to finish": "Qurilishni tugatishga mablag' yetmaydi", "Work is behind schedule": "Ish jadvaldan orqada", "Project file is for another project": "Loyiha fayli boshqa loyihaga tegishli",
    "Rating is below the bank’s minimum": "Reyting bank talabidan past", "Contractor’s rating fell": "Pudratchining reytingi pasaygan",
    "Contractor has no state rating": "Pudratchi davlat reytingida yo'q", "Contractor is on the bad-faith register": "Pudratchi insofsiz ijrochilar reyestrida",
    "Missing or ambiguous": "Ma'lumot yo'q yoki aniq emas", "Unclassified document": "Hujjat turi aniqlanmadi", "Missing request": "Mablag' so'rovi yo'q", "Multiple requests": "Bir nechta so'rov",
    "Missing invoices": "Hisob-fakturalar yo'q", "Project mismatch": "Loyihalar har xil", "Currency mismatch": "Valyutalar har xil", "Nonpositive amount": "Summa nol yoki manfiy", "Total mismatch": "Summalar mos emas",
    # ---- Checks ----
    "Passed": "O'tdi", "Needs a question": "Savol bor", "Could not check": "Tekshirib bo'lmadi",
    "Companies and invoices": "Kompaniyalar va hisob-fakturalar", "Documents": "Hujjatlar", "Project status": "Loyiha holati", "Budget and payments": "Budjet va to'lovlar",
    "Repeats in this request": "Shu so'rovdagi takrorlar", "Repeats from earlier requests": "Avvalgi so'rovlardagi takrorlar", "Supplier STIR": "Yetkazib beruvchining STIRi", "Buyer on invoices": "Hisob-fakturadagi xaridor",
    "Required details": "Zarur ma'lumotlar", "Invoices against the request": "Hisob-fakturalar va so'rov summasi", "Site status": "Obyekt holati", "Contractor": "Pudratchi", "Deadline": "Muddat",
    "Budget lines": "Budjet qatorlari", "Paid against inspected progress": "To'lov va bajarilgan ish", "Request against budget lines": "So'rov va budjet qatorlari", "Earlier payments": "Avvalgi to'lovlar", "Money left to finish": "Tugatish uchun qolgan mablag'", "Schedule": "Ish jadvali",
    "Only one invoice.": "Faqat bitta hisob-faktura bor.", "No invoice was recognised.": "Hisob-faktura topilmadi.", "{n} pair(s) to ask about.": "Aniqlashtiriladigan juftliklar: {n}.",
    "Supplier or invoice number not read: {files}.": "Yetkazib beruvchi yoki raqam o'qilmadi: {files}.", "{n} invoices compared with each other.": "{n} ta hisob-faktura o'zaro solishtirildi.",
    "No earlier invoices entered.": "Avvalgi hisob-fakturalar kiritilmagan.", "Compared with {n} earlier invoice(s).": "Avvalgi {n} ta hisob-faktura bilan solishtirildi.",
    "Read on {n} of {total} invoice(s).{rest}": "{total} ta hisob-fakturadan {n} tasida o'qildi.{rest}", " Names are used for the rest.": " Qolganlari nomi bo'yicha solishtirildi.",
    "The buyer's STIR or the borrower's STIR is missing.": "Xaridorning yoki qarz oluvchining STIRi yo'q.", "{n} invoice(s) name another company.": "{n} ta hisob-fakturada boshqa kompaniya ko'rsatilgan.",
    "Buyer STIR missing: {files}.": "Xaridorning STIRi yo'q: {files}.", "Every buyer is the borrower or the contractor.{note}": "Barcha xaridorlar qarz oluvchi yoki pudratchi.{note}",
    " The official invoice form does not name the project.": " Rasmiy hisob-faktura shaklida loyiha nomi ko'rsatilmaydi.",
    "{n} item(s) to clear up.": "Aniqlashtiriladigan masalalar: {n}.", "{n} documents read.": "{n} ta hujjat o'qildi.",
    "The totals differ.": "Summalar har xil.", "The totals match only because a repeated invoice is counted.": "Summalar faqat takroriy hisob-faktura qo'shilgani uchun mos.", "The totals match.": "Summalar mos.",
    "An amount, a currency or the request is missing, or the currencies differ.": "Summa, valyuta yoki so'rov yo'q, yoki valyutalar har xil.",
    "record viewed {date}": "{date} kuni ko'rilgan", "date of viewing not given": "ko'rilgan sana kiritilmagan", "{status} ({local}), {seen}.": "{local}, {seen}.",
    "No status entered from the ministry's public map.": "Vazirlikning ochiq xaritasidagi holat kiritilmagan.", "The record is {n} days old. Look it up again.": "Ma'lumot {n} kun oldingi. Uni qayta ko'ring.",
    "Enter the date when the record was viewed.": "Ma'lumot ko'rilgan sanani kiriting.", "The viewing date is later than the review date. Correct one of them.": "Ma'lumot ko'rilgan sana tekshiruv sanasidan keyin. Birini to'g'rilang.",
    "by STIR": "STIR bo'yicha", "by name only": "faqat nomi bo'yicha", "The contractor is missing in the request or in the project record.": "So'rovda yoki loyiha ma'lumotida pudratchi yo'q.",
    "Same contractor in the request and the record, matched {basis}.": "So'rovda va loyiha ma'lumotida bitta pudratchi, {basis} solishtirildi.", "Different contractor, compared {basis}.": "Pudratchi boshqa, {basis} solishtirildi.",
    "No deadline entered.": "Muddat kiritilmagan.", "Passed on {date}.": "{date} kuni tugagan.", "No budget entered.": "Budjet kiritilmagan.",
    "The budget is in {budget} and the request is in {request}.": "Budjet valyutasi {budget}, so'rov valyutasi esa {request}.",
    " Not checked: {lines}.": " Tekshirilmadi: {lines}.", "{lines}.{blank}": "{lines}.{blank}", "Missing or invalid values: {lines}.": "Ma'lumot yo'q yoki noto'g'ri: {lines}.",
    "All {n} lines stay within budget.": "{n} ta qatorning barchasi budjet doirasida.", "{line} (over budget)": "{line} (budjetdan oshgan)",
    "No line is more than {n} points ahead of the inspection.": "Hech bir qatorda to'lov bajarilgan ishdan {n} foiz banddan ko'p oldinda emas.",
    "The requested amount or a line amount is missing.": "So'ralgan summa yoki qatorlardan birining summasi yo'q.", "Both total {total}.": "Ikkalasi ham {total}.",
    "The request does not state earlier payments, or a bank amount is missing.": "So'rovda avvalgi to'lovlar ko'rsatilmagan yoki bank summasi yo'q.", "The two totals differ.": "Ikki summa har xil.", "Both say {total}.": "Ikkalasida ham {total}.",
    "Enter the loan left, the developer's own money left and the estimated cost to finish.": "Kredit qoldig'ini, quruvchining o'z mablag'i qoldig'ini va tugatish uchun kerakli summani kiriting.",
    "Short by {short}.": "{short} yetmaydi.", "{available} left for work estimated at {needed}.": "{available} qoladi, qolgan ishlar {needed} deb baholangan.",
    "Start date, deadline or inspected progress is missing.": "Boshlanish sanasi, muddat yoki bajarilgan ish foizi yo'q.", "{used} of the time used, {done} of the work inspected.": "Muddatning {used} qismi o'tgan, ishning {done} qismi bajarilgan.",
    # ---- Where a finding comes from ----
    # ---- Contractor in state registers ----
    "State registers": "Davlat reyestrlari", "Contractor in state registers": "Davlat reyestrlarida pudratchi",
    "Name in the registers": "Reyestrdagi nom", "State rating": "Davlat reytingi", "Rating over 12 months": "12 oylik reyting", "Bad-faith register": "Insofsiz ijrochilar reyestri",
    "rating": "reyting", "bad-faith register": "insofsiz ijrochilar reyestri", "company name": "kompaniya nomi", "row {n}": "{n}-qator",
    "The contractor has not been looked up yet.": "Pudratchi hali reyestrlardan tekshirilmagan.", "The contractor's STIR is missing.": "Pudratchining STIRi yo'q.",
    "The lookup is for STIR {looked_up}, but the contractor has STIR {tin}. Look it up again.": "STIR {looked_up} tekshirilgan, pudratchining STIRi esa {tin}. Qayta tekshiring.",
    "Enter the date when the registers were viewed.": "Reyestrlar ko'rilgan sanani kiriting.",
    "The name is missing in the registers or in the request.": "Nom reyestrda yoki so'rovda yo'q.", "Same company: {name}.": "Kompaniya bir xil: {name}.", "The registers name another company: {name}.": "Reyestrda boshqa kompaniya: {name}.",
    "Not on the register on {date}.": "{date} kuni reyestrda yo'q edi.", "No answer from this register.": "Bu reyestrdan ma'lumot yo'q.", "An earlier entry ended on {date}.": "Avvalgi yozuv {date} kuni tugagan.", "On the register{until}.": "Reyestrda bor{until}.",
    "No rating entered.": "Reyting kiritilmagan.", "No rating was found.": "Reyting topilmadi.", "No rating was found. Enter the bank's minimum to check this.": "Reyting topilmadi. Tekshirish uchun bank talabini kiriting.",
    "No rating was found. The bank's minimum is {minimum}.": "Reyting topilmadi. Bank talabi kamida {minimum}.",
    "Rated only for other work: {category}. Check if the bank accepts it.": "Faqat boshqa ish turi bo'yicha reytingi bor: {category}. Bank buni qabul qilishini aniqlang.",
    "The newest rating is from {date}. It is too old or too new for this review.": "Eng yangi reyting sanasi {date}. Bu tekshiruv uchun juda eski yoki juda yangi.",
    "The rating is {rating} ({date}). Enter the bank's minimum to check it.": "Reyting {rating} ({date}). Tekshirish uchun bank talabini kiriting.",
    "{rating} on {date}. The bank's minimum is {minimum}.": "{date} kuni {rating}. Bank talabi kamida {minimum}.",
    "Only one month is available.": "Faqat bir oylik ma'lumot bor.", "Fell from {old} ({old_date}) to {rating} ({date}).": "Pasaygan: {old} ({old_date}) edi, {rating} ({date}) bo'ldi.",
    "Not lower than before: {rating}.{note}": "Avvalgidan past emas: {rating}.{note}", " It was below the bank's minimum on {dates}.": " Bank talabidan past bo'lgan kunlar: {dates}.",
    "Bank project file": "Bankdagi loyiha fayli", "project ID": "loyiha raqami", "project record": "loyiha ma'lumoti", "budget line {line}": "budjet qatori: {line}", "budget table": "budjet jadvali", "earlier payments": "avvalgi to'lovlar",
    "money left to finish": "qolgan mablag'", "schedule": "ish jadvali", "earlier invoice {number}, {where}": "avvalgi hisob-faktura {number}, {where}", "page {n}": "{n}-bet", "earlier request": "avvalgi so'rov",
    # ---- Reading problems ----
    "Encrypted PDF: supply an unlocked public or approved sample.": "PDF parol bilan himoyalangan. Parolsiz namunani yuklang.", "Public demo limit: 5 pages per PDF.": "Ochiq namoyish cheklovi: bitta PDF 5 betdan oshmasin.",
    "Scan OCR is not installed on this server. Embedded-text PDFs can still be processed.": "Bu serverda skan o'qish dasturi yo'q. Matnli PDF fayllarni o'qish mumkin.",
    "Server scan reader failed. Try a clearer page or an embedded-text PDF.": "Skanni o'qib bo'lmadi. Aniqroq nusxa yoki matnli PDF yuklang.", "Local scan reader failed.": "Skanni o'qib bo'lmadi.",
    "The '{name}' part of the project file is not a list of rows.": "Loyiha faylining '{name}' qismi qatorlar ro'yxati emas.", "This is not a Lailak project file.": "Bu Lailak loyiha fayli emas.",
    "The 'record' or 'registers' part of the project file is not readable.": "Loyiha faylining 'record' yoki 'registers' qismini o'qib bo'lmadi.", "No project details were found in this file.": "Bu faylda loyiha ma'lumotlari topilmadi.",
    "The project file could not be read.": "Loyiha faylini o'qib bo'lmadi.", "It is not valid JSON.": "Fayl JSON shaklida emas.",
    # ---- Frame ----
    "Lailak | Construction finance review": "Lailak | Qurilish krediti so'rovini tekshirish",
    "CONSTRUCTION FINANCE / REVIEW DESK": "QURILISH KREDITLARI / TEKSHIRUV", "Workspace": "Bo'lim", "Document review": "Hujjatlarni tekshirish", "Evidence & benchmark": "Sinov natijalari", "Satellite histories": "Sun'iy yo'ldosh ma'lumotlari", "Pilot plan": "Pilot rejasi",
    "Public prototype": "Ochiq prototip", "Example records are synthetic. Public satellite histories are exploratory.": "Namuna hujjatlar o'ylab topilgan. Sun'iy yo'ldosh ma'lumotlari sinov uchun.",
    "LAILAK / EVIDENCE BEFORE THE NEXT FUNDING DECISION": "LAILAK / TO'LOVDAN OLDIN DALIL",
    "Public demonstration. Use sample or redacted documents. Uploaded files are processed on this app server for the review; do not upload confidential bank or customer records.":
        "Ochiq namoyish. Faqat namuna yoki shaxsiy ma'lumotlari o'chirilgan hujjatlardan foydalaning. Yuklangan fayllar shu ilova serverida o'qiladi. Bank yoki mijozning maxfiy hujjatlarini yuklamang.",
    # ---- Document review ----
    "Check the request. Trace every finding.": "So'rovni tekshiring. Har bir savolning manbasini ko'ring.",
    "Compare a funding request with its supporting invoices, work report and the bank’s own project file. Inspect the original pages and export a review pack.":
        "Mablag' so'rovini hisob-fakturalar, ish hisoboti va bankning loyiha fayli bilan solishtiring. Asl betlarni ko'ring va natijani yuklab oling.",
    "Choose input": "Hujjatlarni tanlang", "Synthetic example": "Tayyor namuna", "Upload documents": "Hujjat yuklash", "Example packet": "Namuna to'plam",
    "Full review: request with problems": "To'liq tekshiruv: muammoli so'rov", "Full review: clean request": "To'liq tekshiruv: muammosiz so'rov", "Clean request": "Muammosiz so'rov (eski namuna)", "Request with repeated support": "Takroriy hisob-fakturali so'rov (eski namuna)",
    "Invented records. The same invoice appears in Latin and in Cyrillic, one invoice is numbered twice, the site is stopped and the budget has three problems.":
        "O'ylab topilgan ma'lumotlar. Bitta hisob-faktura lotin va kirill yozuvida ikki marta berilgan, yana biri ikki xil raqam bilan yozilgan, obyektda ish to'xtagan, budjetda uchta muammo bor.",
    "Invented records. The project is active and every check should pass.": "O'ylab topilgan ma'lumotlar. Loyiha davom etmoqda va barcha tekshiruvlar muammosiz o'tishi kerak.",
    "Invented demonstration records. The clean packet should have no consistency flags. The second packet repeats an invoice and lists more support than the requested amount.":
        "O'ylab topilgan ma'lumotlar. Muammosiz to'plamda savol chiqmasligi kerak. Ikkinchi to'plamda hisob-faktura takrorlangan va jami summa so'ralganidan ko'p.",
    "Download these documents and check them yourself": "Bu hujjatlarni yuklab olib, o'zingiz tekshiring", "Download sample packet": "Namuna to'plamni yuklab olish",
    "Public or redacted PDFs and scans · up to 5 pages per PDF": "Ochiq yoki shaxsiy ma'lumotlari o'chirilgan PDF va skanlar · bitta PDF 5 betgacha", "Please review at most eight documents at a time.": "Bir martada ko'pi bilan sakkizta hujjat yuklang.", "Saved project file (optional)": "Saqlangan loyiha fayli (ixtiyoriy)",
    "OCR engine for synthetic scans": "Namuna skanlarni o'qish dasturi", "Server scan reader": "Serverdagi skan o'qish dasturi", "Baidu Unlimited OCR 2 — official cloud demo": "Baidu Unlimited OCR 2, rasmiy bulutli namoyish",
    "Baidu’s public demo quota is currently exhausted. Use Server scan reader to run this packet; the completed Baidu trials and raw outputs are on the benchmark screen.":
        "Baidu ochiq namoyishining limiti hozir tugagan. Bu to'plam uchun serverdagi dasturdan foydalaning. Baidu bilan o'tkazilgan sinovlar \"Sinov natijalari\" bo'limida.",
    "Only generated sample scans will be sent to Baidu’s official Hugging Face demo. Shared GPU availability and queue times can vary.": "Baidu'ning rasmiy Hugging Face namoyishiga faqat o'ylab topilgan namuna skanlar yuboriladi. Navbat vaqti har xil bo'lishi mumkin.",
    "Full review: contractor’s rating fell": "To'liq tekshiruv: pudratchining reytingi pasaygan",
    "Invented records. The documents are the same as in the clean request and every total matches. Only the contractor’s rating changed this month.":
        "O'ylab topilgan ma'lumotlar. Hujjatlar xatosiz so'rovdagi bilan bir xil va barcha summalar mos. Faqat pudratchining reytingi shu oyda o'zgargan.",
    "Bank project file: status, contractor, budget and earlier invoices": "Bankdagi loyiha fayli: holat, pudratchi, budjet va avvalgi hisob-fakturalar",
    "Bank’s minimum rating for contractors": "Bank pudratchidan talab qiladigan eng past reyting",
    "The button sends only this STIR to the ministry’s public site. You can also open the pages and type in what they show. Look the contractor up again before every payment.":
        "Tugma vazirlikning ochiq saytiga faqat shu STIRni yuboradi. Sahifalarni o'zingiz ochib, undagi ma'lumotni kiritsangiz ham bo'ladi. Pudratchini har bir to'lovdan oldin qayta tekshiring.",
    "Look up this STIR now": "Shu STIRni hozir tekshirish", "Asking the state registers. This can take up to 30 seconds. Do not change anything until it finishes.": "Davlat reyestrlaridan so'ralmoqda. Bu 30 soniyagacha davom etishi mumkin. Tugaguncha hech narsani o'zgartirmang.",
    "These registers did not answer: {parts}. Open the page and type in what it shows.": "Bu ma'lumotlar olinmadi: {parts}. Sahifani ochib, undagi ma'lumotni kiriting.",
    "Open the rating page": "Reyting sahifasini ochish", "Open the bad-faith register": "Insofsiz ijrochilar reyestrini ochish",
    "STIR that was looked up": "Tekshirilgan STIR", "Company name in the registers": "Reyestrdagi kompaniya nomi", "Date the registers were viewed": "Reyestrlar ko'rilgan sana",
    "Is there a rating?": "Reytingi bormi?", "On the bad-faith register?": "Insofsiz ijrochilar reyestridami?", "Yes": "Ha", "No": "Yo'q", "Listed until": "Reyestrda turish muddati",
    "Rating date": "Reyting sanasi", "Rating": "Reyting", "Score": "Ball",
    "Enter the contractor's 9-digit STIR first.": "Avval pudratchining 9 xonali STIRini kiriting.",
    "STIRs that start with 000000 are invented samples, so they are not looked up.": "000000 bilan boshlanadigan STIRlar o'ylab topilgan namunalar, shuning uchun ular tekshirilmaydi.",
    "Look the project up on the ministry’s public map and type in what it shows. The app does not collect it. Empty fields are reported as “Could not check”.":
        "Loyihani vazirlikning ochiq xaritasidan toping va undagi ma'lumotni kiriting. Ilova uni o'zi olmaydi. Bo'sh maydonlar \"Tekshirib bo'lmadi\" deb ko'rsatiladi.",
    "Site status on the public map": "Ochiq xaritadagi obyekt holati", "Not entered": "Kiritilmagan", "In progress": "Jarayonda", "Stopped": "To'xtatilgan", "Frozen": "Muzlatilgan", "Date the map was viewed": "Xarita ko'rilgan sana", "Review date": "Tekshiruv sanasi",
    "Contractor on the map": "Xaritadagi pudratchi", "Contractor STIR": "Pudratchining STIRi", "Project ID": "Loyiha raqami", "Construction start": "Qurilish boshlangan sana", "Deadline on the map": "Xaritadagi muddat", "Budget currency": "Budjet valyutasi",
    "Budget line": "Budjet qatori", "Budget": "Budjet", "Paid earlier": "Avval to'langan", "In this request": "Shu so'rovda", "Work inspected, %": "Bajarilgan ish, %",
    "Loan left before this payment": "Shu to'lovgacha kredit qoldig'i", "Developer’s own money left": "Quruvchining o'z mablag'i qoldig'i", "Estimated cost to finish after this payment": "Shu to'lovdan keyin tugatish uchun kerakli summa",
    "Invoices from earlier requests and other projects": "Avvalgi so'rovlar va boshqa loyihalardagi hisob-fakturalar", "Project and request": "Loyiha va so'rov", "Supplier": "Yetkazib beruvchi", "Invoice number": "Hisob-faktura raqami", "Amount": "Summa", "Currency": "Valyuta", "Date": "Sana", "Save this project file (JSON)": "Loyiha faylini saqlash (JSON)",
    "Extract and review": "O'qish va tekshirish", "Reading source documents...": "Hujjatlar o'qilmoqda...", "File exceeds 5 MB demo limit.": "Fayl 5 MB dan katta. Bu namoyish cheklovi.", "Review ready": "Tekshiruv tayyor",
    "Source documents": "Hujjatlar", "Items to clarify": "Savollar", "Requested": "So'ralgan summa", "Listed support": "Hisob-fakturalar jami", "Unverified": "Aniqlanmadi",
    "What needs attention": "Nimaga e'tibor berish kerak", "No inconsistency found by the current rules. Authenticity and completed work still need confirmation.": "Amaldagi qoidalar bo'yicha nomuvofiqlik topilmadi. Hujjatlarning haqiqiyligi va ish bajarilganini alohida tasdiqlash kerak.",
    "Checks that could not be done: {n}. Information is missing or does not match. See “What was checked” below.": "Bajarib bo'lmagan tekshiruvlar: {n}. Ma'lumot yo'q yoki mos emas. Pastdagi \"Nimalar tekshirildi\" jadvaliga qarang.",
    "Sources": "Manbalar", "What was checked": "Nimalar tekshirildi", "{passed} passed · {questions} need a question · {blank} could not be checked": "{passed} tasi o'tdi · {questions} tasida savol bor · {blank} tasini tekshirib bo'lmadi",
    "Area": "Bo'lim", "Check": "Tekshiruv", "Result": "Natija", "Detail": "Izoh",
    "Question letter to the borrower": "Qarz oluvchiga savollar xati", "Some items need a correction by the reviewer, so they are not in the letter.": "Ba'zi masalalarni xodimning o'zi to'g'rilashi kerak, shuning uchun ular xatga kiritilmagan.",
    "Letter language": "Xat tili", "Questions to include": "Xatga kiritiladigan savollar", "Draft letter": "Xat loyihasi", "Download letter (TXT)": "Xatni yuklab olish (TXT)",
    "Read and edit the draft before using it. Changing the language, the questions or the project file writes a new draft. The app does not send anything.": "Xatni ishlatishdan oldin o'qing va tahrirlang. Til, savollar yoki loyiha fayli o'zgarsa, yangi matn yoziladi. Ilova hech narsa yubormaydi.",
    "Check the extracted fields against the page": "O'qilgan ma'lumotni hujjat bilan solishtiring", "Source document": "Hujjat", "Page": "Bet", "Field": "Maydon", "Extracted value": "O'qilgan qiymat", "Source page": "Bet raqami", "yes": "ha",
    "Identifier contains Cyrillic characters. Compare it carefully with the source before matching records.": "Raqamda kirill harflari bor. Uni hujjat bilan diqqat bilan solishtiring.", "Extraction": "O'qish usuli", "official invoice form": "rasmiy hisob-faktura shakli",
    "Embedded PDF text": "PDF ichidagi matn", "Apple Vision OCR": "Apple Vision skan o'qish dasturi", "Tesseract server OCR": "Tesseract skan o'qish dasturi", "Baidu Unlimited OCR 2 official demo": "Baidu Unlimited OCR 2 rasmiy namoyishi",
    "Original extracted text and regions": "Hujjatdan o'qilgan asl matn", "Download original source": "Asl hujjatni yuklab olish",
    "Record the reviewer’s next action": "Xodimning keyingi qadami", "Action": "Qadam", "Request clarification": "Tushuntirish so'rash", "Order site inspection": "Obyekt ko'rigini buyurish", "Refer to credit team": "Kredit bo'limiga yuborish", "Record review; await next update": "Tekshiruvni qayd etib, yangi ma'lumotni kutish",
    "Review notes": "Izohlar", "Which discrepancy needs an explanation? Which document or inspection would settle it?": "Qaysi nomuvofiqlikni tushuntirish kerak? Uni qaysi hujjat yoki ko'rik hal qiladi?",
    "I checked the extracted amounts and identifiers against the source pages.": "O'qilgan summa va raqamlarni asl hujjat bilan solishtirdim.", "Download review record (JSON)": "Tekshiruv natijasini yuklab olish (JSON)", "Download printable review (HTML)": "Chop etish uchun hisobot (HTML)",
    "Lailak / funding review": "Lailak / mablag' so'rovi tekshiruvi", "Prototype consistency review. Human verification required.": "Prototip natijasi. Xodim tekshirishi shart.", "Reviewer action": "Xodimning qadami", "Limitations": "Cheklovlar",
    "Reads embedded PDF text directly; scans use a pretrained reader. Fields are found by their labels, and on the official invoice form by position. Findings use arithmetic and matching rules. The form reader was tested on invented invoices drawn in the official layout, not on real ones. Funding decisions remain with the bank.":
        "PDF ichidagi matn bevosita, skanlar esa tayyor dastur yordamida o'qiladi. Ma'lumotlar yozuvlar bo'yicha, rasmiy hisob-fakturada esa joylashuvi bo'yicha topiladi. Savollar arifmetika va solishtirish qoidalari asosida chiqadi. Rasmiy shaklni o'qish haqiqiy emas, shu shaklda chizilgan o'ylab topilgan hisob-fakturalarda sinalgan. To'lov haqidagi qarorni bank qabul qiladi.",
    "Synthetic test examples do not establish performance on bank records.": "O'ylab topilgan namunalar bank hujjatlaridagi aniqlikni isbotlamaydi.", "A discrepancy requires clarification; it is not proof of fraud.": "Nomuvofiqlikni aniqlashtirish kerak. U firibgarlik isboti emas.",
    "Amounts must be checked against source pages before a funding decision.": "To'lov qaroridan oldin summalarni asl hujjat bilan solishtirish shart.", "Project status and budget come from the bank's own file. The app does not look them up.": "Loyiha holati va budjet bankning o'z faylidan olinadi. Ilova ularni o'zi qidirmaydi.",
    "The rating and the bad-faith register describe the company, not this building.": "Reyting va insofsiz ijrochilar reyestri kompaniyani tavsiflaydi, bu binoni emas.",
    "No construction percentage, structural safety or payment approval is inferred.": "Ilova qurilish foizi, bino xavfsizligi yoki to'lovga ruxsat haqida xulosa chiqarmaydi.",
    # ---- Fields in the extracted table ----
    "project_id": "loyiha raqami", "invoice_id": "hisob-faktura raqami", "date": "sana", "supplier": "yetkazib beruvchi", "seller_tin": "yetkazib beruvchining STIRi", "buyer": "xaridor", "buyer_tin": "xaridorning STIRi", "amount": "summa", "currency": "valyuta",
    "requested_amount": "so'ralgan summa", "claimed_stage": "bajarilgan ish bosqichi", "borrower": "qarz oluvchi", "borrower_tin": "qarz oluvchining STIRi", "contractor": "pudratchi", "contractor_tin": "pudratchining STIRi", "paid_before": "avval to'langan",
    "contract": "shartnoma raqami", "contract_date": "shartnoma sanasi", "amount_before_vat": "QQSsiz summa", "vat": "QQS summasi",
    "_ambiguous": "aniq emas", "_requires_review": "tekshirish kerak", "_unverified": "tasdiqlanmagan", "_invalid": "noto'g'ri",
    # ---- Test results ----
    "Results you can inspect.": "O'zingiz tekshira oladigan natijalar.",
    "The published test set contains generated invoices with known answers. The 69/72 and 36/36 scores below were measured using the Mac Apple Vision workflow. This hosted edition uses a different scan reader, Tesseract. Those historical scores are not its measured accuracy.":
        "Ochiq sinov to'plamida javoblari oldindan ma'lum, o'ylab topilgan hisob-fakturalar bor. Quyidagi 69/72 va 36/36 natijalar Mac kompyuterida Apple Vision bilan olingan. Saytda boshqa dastur, Tesseract ishlaydi. Shuning uchun bu natijalar saytning aniqligini bildirmaydi.",
    "These scores belong to the parser version named below. Tax ID, buyer, contractor and earlier-payment fields were added on 25 December 2026, and the official invoice form on 26 December 2026. They are not part of this benchmark.":
        "Bu natijalar quyida ko'rsatilgan versiyaga tegishli. STIR, xaridor, pudratchi va avvalgi to'lov maydonlari 2026-yil 25-dekabrda, rasmiy hisob-faktura shakli 26-dekabrda qo'shilgan. Ular bu sinovga kirmaydi.",
    "Exact fields on this set": "To'g'ri o'qilgan maydonlar", "Complete documents": "To'liq to'g'ri hujjatlar", "Median extraction": "O'qish vaqti (mediana)", "Document": "Hujjat", "Language": "Til", "Format": "Format", "Correct fields": "To'g'ri maydonlar", "Fields": "Maydonlar", "Errors": "Xatolar", "None": "Yo'q", "Seconds": "Soniya",
    "The templates share label families with the parser, and defects discovered in the first run were used to improve it. This is a transparent regression benchmark, not a blind real-world accuracy estimate.":
        "Namunalardagi yozuvlar dastur biladigan yozuvlarga o'xshash, birinchi sinovdagi xatolar esa dasturni yaxshilash uchun ishlatilgan. Bu ochiq nazorat sinovi. U haqiqiy hujjatlardagi aniqlikni ko'rsatmaydi.",
    "Download benchmark with every answer": "Sinovni barcha javoblar bilan yuklab olish", "Packet checks and reproducibility": "To'plamlar tekshiruvi va qayta sinash", "Download test documents and answer key": "Sinov hujjatlari va javoblarini yuklab olish",
    "Fresh layout challenge / parser frozen": "Yangi shakllardagi sinov / dastur o'zgartirilmagan", "Exact fields on new synthetic layouts": "Yangi shakllarda to'g'ri o'qilgan maydonlar",
    "Six generated row-table documents, three languages, native PDFs and scans. The parser hash was fixed before testing and was not changed after seeing this result. These are still synthetic documents, not an external bank holdout.":
        "Uch tilda oltita o'ylab topilgan jadvalli hujjat, PDF va skanlar. Dastur sinovdan oldin qotirilgan va natijadan keyin o'zgartirilmagan. Bular ham haqiqiy bank hujjatlari emas.",
    "Download frozen challenge results": "Sinov natijalarini yuklab olish", "Baidu Unlimited OCR 2 / official-model trial": "Baidu Unlimited OCR 2 / rasmiy model sinovi", "The official model returned the synthetic invoice. Its six expected fields can be checked below.": "Rasmiy model namuna hisob-fakturani o'qidi. Oltita maydonni quyida tekshirish mumkin.",
    "Observed wall time: {n} seconds including remote queue and network. One synthetic page; no broad accuracy or production latency claim.": "Umumiy vaqt: {n} soniya, navbat va tarmoq bilan birga. Bu bitta namuna bet. U umumiy aniqlik yoki tezlikni bildirmaydi.",
    "Original model output": "Modelning asl javobi", "Additional official-model language trials": "Rasmiy modelning boshqa tillardagi sinovlari", "Exact fields": "To'g'ri maydonlar", "Observed seconds": "Sarflangan soniya", "Status": "Holat",
    "English, Russian and Uzbek Latin: 18 of 18 fields across three generated pages. This small test is not a general accuracy estimate or a fair model comparison with the larger local test.": "Ingliz, rus va o'zbek (lotin) tillari: uchta namuna betda 18 maydondan 18 tasi. Bu kichik sinov umumiy aniqlikni bildirmaydi va kattaroq mahalliy sinov bilan taqqoslashga yaramaydi.",
    "The working upload workflow uses the server scan reader. The Baidu trial is a separate recorded experiment on synthetic data. A production Baidu deployment is not connected.": "Yuklangan hujjatlarni serverdagi dastur o'qiydi. Baidu sinovi namuna ma'lumotlarda alohida o'tkazilgan. Baidu ishchi tizimga ulanmagan.",
    # ---- Satellite page ----
    "Site evidence with a corrected method.": "Tuzatilgan usul bilan obyekt ma'lumotlari.", "Example": "Namuna", "One radar track and pass": "Bitta radar yo'nalishi", "Pixel-masked vegetation index": "O'simlik indeksi (bulutlar chiqarib tashlangan)", "Download corrected observations": "Tuzatilgan kuzatuvlarni yuklab olish",
    "Fixed Sentinel-1A track 173 ascending / IW. Optical data uses a common 20m grid, cloud/shadow/snow rejection and processing-baseline offsets. Missing values remain missing.": "Sentinel-1A, 173-yo'nalish, ko'tariluvchi / IW. Optik ma'lumot umumiy 20 metrli to'rda, bulut, soya va qor chiqarib tashlangan, ishlov berish farqi hisobga olingan. Yo'q qiymatlar bo'sh qoldirilgan.",
    "The corrected satellite rerun is still processing.": "Tuzatilgan sun'iy yo'ldosh hisobi hali tugamagan.",
    "These are public examples with no independently verified construction labels or crop records. The rerun repairs extraction; it does not establish stage accuracy. Native boundaries remain to be verified.":
        "Bular ochiq misollar. Qurilish bosqichi yoki ekin ma'lumoti mustaqil tasdiqlanmagan. Qayta hisoblash faqat o'qish xatosini tuzatadi va qurilish bosqichini aniqlashni isbotlamaydi. Obyekt chegaralarini hali tekshirish kerak.",
    # ---- Pilot page ----
    "The next evidence must come from a lender.": "Keyingi dalilni bank berishi kerak.", "First pilot: one construction funding-review workflow. Obtain an approved historical request, the documents the officer used, and the actual review outcome.": "Birinchi pilot: qurilish krediti bo'yicha bitta tekshiruv jarayoni. Tasdiqlangan eski so'rov, xodim ishlatgan hujjatlar va haqiqiy tekshiruv natijasi kerak.",
    "1. Compare preparation and review time with and without Lailak.\n2. Count extraction corrections, false flags and missed discrepancies.\n3. Test whether adding satellite evidence changes a useful action.\n4. Agree the success criteria with the budget owner before evaluating cases.":
        "1. Lailak bilan va usiz tayyorlash hamda tekshirish vaqtini solishtirish.\n2. O'qishdagi tuzatishlar, keraksiz savollar va o'tkazib yuborilgan nomuvofiqliklarni sanash.\n3. Sun'iy yo'ldosh ma'lumoti foydali qarorni o'zgartiradimi, sinash.\n4. Baholashdan oldin muvaffaqiyat mezonlarini budjet egasi bilan kelishish.",
    "Proposed target: reduce total preparation and review time by 30%, including corrections. This is a target, not an achieved saving.": "Taklif etilgan maqsad: tayyorlash va tekshirish vaqtini tuzatishlar bilan birga 30 foizga kamaytirish. Bu maqsad. Hali erishilgan natija emas.",
    "Our current examples and document tests use synthetic or public data. No banker assessment, customer traction or paid pilot has been claimed.": "Hozirgi namuna va sinovlar o'ylab topilgan yoki ochiq ma'lumotlarga asoslangan. Bizda hali bank xodimining bahosi, mijoz yoki pullik pilot yo'q.",
    "Buyer escrow is held until commissioning; a bank’s construction loan can have separate tranche conditions. Confirm those conditions for each lending product.": "Eskrou hisobidagi xaridor puli bino topshirilguncha saqlanadi. Bankning qurilish krediti esa alohida bosqichli shartlarga ega bo'lishi mumkin. Bu shartlarni har bir kredit turi uchun aniqlang.",
}
