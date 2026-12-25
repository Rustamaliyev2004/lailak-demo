"""Turn findings into a draft question letter to the borrower, in Uzbek or Russian.

The officer edits and sends it. The app never sends anything.
"""
from datetime import timedelta

from contractor import REGISTERS
from identity import parse_date
from project_checks import money

LANGUAGES = {"O'zbekcha": "uz", "Русский": "ru"}
# These need a correction inside the bank, not an answer from the borrower.
INTERNAL = {"unclassified_document", "missing_request", "multiple_requests", "project_file_mismatch"}

FIELDS = {
    "uz": {"project_id": "loyiha raqami", "invoice_id": "hisob-faktura raqami", "date": "sana", "supplier": "yetkazib beruvchi",
           "amount": "summa", "currency": "valyuta", "requested_amount": "so'ralgan summa", "claimed_stage": "bajarilgan ish bosqichi",
           "seller_tin": "yetkazib beruvchining STIRi", "buyer_tin": "xaridorning STIRi"},
    "ru": {"project_id": "номер проекта", "invoice_id": "номер счёта-фактуры", "date": "дата", "supplier": "поставщик",
           "amount": "сумма", "currency": "валюта", "requested_amount": "запрашиваемая сумма", "claimed_stage": "этап выполненных работ",
           "seller_tin": "ИНН поставщика", "buyer_tin": "ИНН покупателя"},
}
STATUS = {
    "uz": {"Stopped": "to'xtatilgan", "Frozen": "muzlatilgan"},
    "ru": {"Stopped": "остановлен", "Frozen": "заморожен"},
}
QUESTIONS = {
    "uz": {
        "repeated_invoice": "{names}{tin_text}: {number}-raqamli hisob-faktura bir martadan ortiq taqdim etilgan{where_text}. Summasi: {amount}. Bu bitta hujjatning takroriy nusxasimi yoki alohida yetkazib berishmi? Tasdiqlovchi hujjatni yuboring.",
        "possible_repeat": "{names}{tin_text}: {number} va {other_number}-raqamli hisob-fakturalarning summasi bir xil ({amount}){where_text}. Bular ikkita alohida yetkazib berishmi? Har biri uchun yuk xati yoki qabul qilish dalolatnomasini yuboring.",
        "tax_id_conflict": "{number}-raqamli hisob-fakturada {supplier} uchun ikki xil STIR ko'rsatilgan: {tin} va {other_tin}. Qaysi biri to'g'ri?",
        "tax_id_name_mismatch": "STIR {tin} ikki xil nom bilan ko'rsatilgan: {supplier} va {other}. Qaysi biri to'g'ri?",
        "tax_id_invalid": "Hujjatdagi STIR noto'g'ri ko'rinadi: {value}. To'g'ri raqamni yuboring.",
        "buyer_mismatch": "{number}-raqamli hisob-fakturada xaridor sifatida STIR {tin} ko'rsatilgan. Bu qarz oluvchi ham, pudratchi ham emas. Ushbu xarid loyihaga qanday bog'liq?",
        "missing_or_ambiguous": "Hujjatda quyidagi ma'lumotlar yo'q yoki aniq emas: {field_names}. To'g'ri ma'lumotni yuboring.",
        "missing_invoices": "So'rovga hisob-fakturalar ilova qilinmagan. Ularni yuboring.",
        "project_mismatch": "Hujjatlarda turli loyiha raqamlari ko'rsatilgan: {projects}. Qaysi biri to'g'ri?",
        "currency_mismatch": "Hujjatlarda turli valyutalar ko'rsatilgan. Qaysi kurs qo'llangan? Tasdiqlovchi hujjatni yuboring.",
        "nonpositive_amount": "Hisob-fakturalardan birida summa nolga teng yoki manfiy. Bu qaytarish yoki tuzatish hujjatimi?",
        "total_mismatch": "So'ralgan summa {requested}, ilova qilingan hisob-fakturalar jami esa {listed}. Farqning sababini tushuntiring.",
        "project_not_active": "Loyiha ma'lumotlarida obyekt holati \"{status_text}\" deb ko'rsatilgan{checked_text}. Buning sababi nima va ish qachon davom etadi? Tasdiqlovchi hujjatni yuboring.",
        "contractor_mismatch": "So'rovda pudratchi sifatida {asked}, loyiha ma'lumotlarida esa {on_record} ko'rsatilgan. Pudratchi almashganmi? Shartnomani yuboring.",
        "deadline_passed": "Loyihaning belgilangan muddati {deadline} kuni tugagan. Yangi muddat va uni tasdiqlovchi hujjatni yuboring.",
        "line_overdrawn": "\"{line}\" bo'yicha avvalgi to'lovlar va ushbu so'rov jami {total}. Tasdiqlangan budjet {budget}, ya'ni {over} ortiq. Ortiqcha summaning sababi va manbasini tushuntiring.",
        "ahead_of_progress": "Ushbu to'lov bilan \"{line}\" bo'yicha budjetning {share} qismi to'langan bo'ladi. Oxirgi tekshiruvda ishning {inspected} qismi bajarilgani qayd etilgan. Farqni tushuntiring va bajarilgan ishlar dalolatnomasini yuboring.",
        "rows_total_mismatch": "So'ralgan summa {requested}, budjet qatorlari bo'yicha jami esa {rows}. Summa ishlar bo'yicha qanday taqsimlanganini yuboring.",
        "earlier_total_changed": "So'rovda avvalgi to'lovlar {stated} deb ko'rsatilgan. Bank ma'lumotlarida bu summa {recorded}. {gap} farqning sababini tushuntiring.",
        "funds_short": "Ushbu to'lovdan keyin {available} mablag' qoladi. Qolgan ishlar {needed} deb baholangan. Yetishmayotgan {short} qaysi manbadan qoplanadi?",
        "behind_schedule": "Loyiha muddatining {used} qismi o'tgan, ishning esa {done} qismi bajarilgan. Yangilangan ish jadvalini yuboring.",
        "rating_below_minimum": "{contractor}{tin_text}: pudratchining davlat reytingi {date} holatiga {rating}. Bank talabi kamida {minimum}. Buning sababini tushuntiring va reytingni qachon va qanday oshirish rejalashtirilganini yozing.",
        "rating_fell": "{contractor}{tin_text}: pudratchining davlat reytingi pasaygan. {old_date} kuni {old} edi, {date} kuni {rating} bo'ldi. Buning sababini tushuntiring.",
        "contractor_not_rated": "{contractor}{tin_text}: pudratchi davlat reytingida topilmadi. Bank talabi kamida {minimum}. STIR to'g'rimi? Reytingni tasdiqlovchi hujjatni yuboring.",
        "contractor_bad_faith": "{contractor}{tin_text}: pudratchi insofsiz ijrochilarning yagona reyestrida ko'rsatilgan{until_text}. Bu bo'yicha tushuntirish va tasdiqlovchi hujjatlarni yuboring.",
    },
    "ru": {
        "repeated_invoice": "{names}{tin_text}: счёт-фактура № {number} представлена более одного раза{where_text}. Сумма: {amount}. Это копия одного документа или отдельная поставка? Приложите подтверждающий документ.",
        "possible_repeat": "{names}{tin_text}: у счетов-фактур № {number} и № {other_number} одинаковая сумма ({amount}){where_text}. Это две отдельные поставки? Приложите накладную или акт приёмки по каждой.",
        "tax_id_conflict": "В счёте-фактуре № {number} для {supplier} указаны два разных ИНН: {tin} и {other_tin}. Какой из них верный?",
        "tax_id_name_mismatch": "ИНН {tin} указан с двумя разными названиями: {supplier} и {other}. Какое из них верное?",
        "tax_id_invalid": "ИНН в документе выглядит неверным: {value}. Сообщите правильный номер.",
        "buyer_mismatch": "В счёте-фактуре № {number} покупателем указана компания с ИНН {tin}. Это не заёмщик и не подрядчик. Как эта покупка связана с проектом?",
        "missing_or_ambiguous": "В документе отсутствуют или неясны данные: {field_names}. Пришлите правильные сведения.",
        "missing_invoices": "К заявке не приложены счета-фактуры. Пришлите их.",
        "project_mismatch": "В документах указаны разные номера проекта: {projects}. Какой из них верный?",
        "currency_mismatch": "В документах указаны разные валюты. Какой курс применён? Приложите подтверждающий документ.",
        "nonpositive_amount": "В одной из счетов-фактур сумма равна нулю или отрицательная. Это возврат или корректировка?",
        "total_mismatch": "Запрашиваемая сумма: {requested}. Сумма приложенных счетов-фактур: {listed}. Объясните разницу.",
        "project_not_active": "В данных проекта статус объекта указан как «{status_text}»{checked_text}. В чём причина и когда возобновятся работы? Приложите подтверждающий документ.",
        "contractor_mismatch": "В заявке подрядчиком указан {asked}, а в данных проекта — {on_record}. Подрядчик сменился? Пришлите договор.",
        "deadline_passed": "Установленный срок проекта истёк {deadline}. Сообщите новый срок и приложите подтверждающий документ.",
        "line_overdrawn": "По статье «{line}» прошлые платежи и эта заявка составляют {total}. Утверждённый бюджет: {budget}, превышение: {over}. Объясните причину и источник покрытия превышения.",
        "ahead_of_progress": "С этим платежом по статье «{line}» будет оплачено {share} бюджета. При последней проверке зафиксировано выполнение {inspected} работ. Объясните разницу и пришлите акт выполненных работ.",
        "rows_total_mismatch": "Запрашиваемая сумма: {requested}. Сумма по статьям бюджета: {rows}. Пришлите распределение суммы по видам работ.",
        "earlier_total_changed": "В заявке прошлые платежи указаны как {stated}. По данным банка они составляют {recorded}. Объясните разницу в {gap}.",
        "funds_short": "После этого платежа останется {available}. Оставшиеся работы оцениваются в {needed}. Из какого источника будет покрыта нехватка в размере {short}?",
        "behind_schedule": "Прошло {used} срока проекта, а выполнено {done} работ. Пришлите обновлённый график работ.",
        "rating_below_minimum": "{contractor}{tin_text}: государственный рейтинг подрядчика на {date} — {rating}. Требование банка: не ниже {minimum}. Объясните причину и напишите, когда и как планируется повысить рейтинг.",
        "rating_fell": "{contractor}{tin_text}: государственный рейтинг подрядчика снизился. {old_date} был {old}, {date} стал {rating}. Объясните причину.",
        "contractor_not_rated": "{contractor}{tin_text}: подрядчик не найден в государственном рейтинге. Требование банка: не ниже {minimum}. Верен ли ИНН? Приложите документ, подтверждающий рейтинг.",
        "contractor_bad_faith": "{contractor}{tin_text}: подрядчик указан в едином реестре недобросовестных исполнителей{until_text}. Пришлите объяснение и подтверждающие документы.",
    },
}
TEXT = {
    "uz": {
        "sample": "NAMUNA. Barcha ma'lumotlar o'ylab topilgan.",
        "title": "Mablag' so'rovi bo'yicha savollar", "to": "Kimga", "project": "Loyiha", "request": "So'rov",
        "missing_name": "[qarz oluvchi nomi]", "sources": "Manba", "page": "{page}-bet", "bank": "bank ma'lumotlari", "registers": "davlat reyestri",
        "intro": "Assalomu alaykum!\n\nMablag' so'rovingizni ko'rib chiqyapmiz. Qaror qabul qilishdan oldin quyidagi savollarga javob berishingizni so'raymiz.",
        "close": "Javob va tasdiqlovchi hujjatlarni {deadline} gacha yuboring. Bu savollar ma'lumotlarni aniqlashtirish uchun berilmoqda. Ular qoidabuzarlik aniqlanganini anglatmaydi.",
        "sign": "Hurmat bilan,\n[Ism, lavozim]\n[Bank nomi]",
        "where": ", jumladan avvalgi so'rovda ({where})", "checked": " ({date} holatiga)", "tin": " (STIR {tin})", "until": " ({date} gacha)", "no_amount": "aniqlanmagan",
    },
    "ru": {
        "sample": "ОБРАЗЕЦ. Все данные вымышленные.",
        "title": "Вопросы по заявке на финансирование", "to": "Кому", "project": "Проект", "request": "Заявка",
        "missing_name": "[название заёмщика]", "sources": "Источник", "page": "стр. {page}", "bank": "данные банка", "registers": "государственный реестр",
        "intro": "Здравствуйте!\n\nМы рассматриваем вашу заявку на финансирование. До принятия решения просим ответить на следующие вопросы.",
        "close": "Пришлите ответы и подтверждающие документы до {deadline}. Вопросы заданы для уточнения данных. Они не означают, что выявлено нарушение.",
        "sign": "С уважением,\n[Имя, должность]\n[Название банка]",
        "where": ", в том числе в прошлой заявке ({where})", "checked": " (по состоянию на {date})", "tin": " (ИНН {tin})", "until": " (до {date})", "no_amount": "не определена",
    },
}


def for_borrower(findings):
    return [f for f in findings if f["code"] not in INTERNAL]


def question(finding, lang):
    data, text = dict(finding.get("data") or {}), TEXT[lang]
    data["amount"] = data.get("amount") or text["no_amount"]
    data["tin_text"] = text["tin"].format(tin=data["tin"]) if data.get("tin") else ""
    data["where_text"] = text["where"].format(where=data["where"]) if data.get("where") else ""
    data["checked_text"] = text["checked"].format(date=data["checked_on"]) if data.get("checked_on") else ""
    data["until_text"] = text["until"].format(date=data["until"]) if data.get("until") else ""
    data["status_text"] = STATUS[lang].get(data.get("status"), data.get("status", ""))
    data["field_names"] = ", ".join(FIELDS[lang].get(k, k) for k in data.get("fields", []))
    return QUESTIONS[lang][finding["code"]].format(**data).strip()


def source_text(finding, lang):
    text, parts = TEXT[lang], []
    for source in finding["sources"]:
        part = f"{source['file']}, {text['page'].format(page=source['page'])}" if source.get("page") else text["registers" if source["file"] == REGISTERS else "bank"]
        if part not in parts:
            parts.append(part)
    return "; ".join(parts)


def draft(result, findings, lang, reply_days=5, sample=False):
    """Return the letter as plain text, ready to edit."""
    text = TEXT[lang]
    request = next((d["fields"] for d in result["documents"] if d["kind"] == "request"), {})
    requested = result.get("requested_amount")
    amount = money(requested, result.get("currency") or "") if requested else ""
    sent = parse_date(request.get("date"))
    lines = [text["sample"], ""] if sample else []
    lines += [text["title"], "", f"{text['to']}: {request.get('borrower') or text['missing_name']}"]
    lines += [f"{text['project']}: {request.get('project_id') or '-'}"]
    lines += [f"{text['request']}: {', '.join(x for x in (amount.strip(), f'{sent:%d.%m.%Y}' if sent else '') if x) or '-'}", "", text["intro"], ""]
    for i, finding in enumerate(findings, 1):
        lines += [f"{i}. {question(finding, lang)}", f"   {text['sources']}: {source_text(finding, lang)}", ""]
    deadline = parse_date(result["review_date"]) + timedelta(days=reply_days)
    return "\n".join(lines + [text["close"].format(deadline=f"{deadline:%d.%m.%Y}"), "", text["sign"]])
