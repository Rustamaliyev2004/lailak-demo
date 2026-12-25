"""Draw an invented invoice in the layout of the official Uzbek form (annex 1).

The form: https://lex.uz/uz/docs/-4948595. This is our own drawing of it, not a file from an
e-invoice operator. Needs macOS Arial.
"""
from decimal import ROUND_HALF_UP, Decimal

import pymupdf as fitz

ARIAL = "/System/Library/Fonts/Supplemental/Arial.ttf"
CENT = Decimal("0.01")
TEXT = {
    "uz": dict(contract="{y}-yil “{d:02d}” {m} dagi {n}-son shartnomaga", number="{y}-yil “{d:02d}” {m} dagi {n}-son", title="HISOBVARAQ-FAKTURA",
               parties=("Yetkazib beruvchi", "Sotib oluvchi"), tin=("Yetkazib beruvchining identifikatsiya raqami (STIR)", "Sotib oluvchining identifikatsiya raqami (STIR)"),
               rest=("Manzil:", "QQS ro‘yxat raqami", "Bank hisobvarag‘i", "Bank MFO"), address="Toshkent sh., Namuna ko‘chasi, 1", total="Jami", no_vat="QQSsiz",
               head=("T/r", "Tovar (xizmat)lar nomi", "Identifikatsiya kodi", "O‘lchov birligi", "Miqdori", "Narxi", "Yetkazib berish qiymati", "QQS stavka", "QQS summa", "QQSni hisobga olgan holda qiymati"),
               sign=("Rahbar ______________", "Oldim ______________"), note="NAMUNA. O‘YLAB TOPILGAN MA’LUMOT",
               months="yanvar fevral mart aprel may iyun iyul avgust sentabr oktabr noyabr dekabr".split()),
    "cyr": dict(contract="{y} йил «{d:02d}» {m} даги {n}-сон шартномага", number="{y} йил «{d:02d}» {m} даги {n}-сон", title="ҲИСОБВАРАҚ-ФАКТУРА",
                parties=("Етказиб берувчи", "Сотиб олувчи"), tin=("Етказиб берувчининг идентификация рақами (СТИР)", "Сотиб олувчининг идентификация рақами (СТИР)"),
                rest=("Манзил:", "ҚҚС рўйхат рақами", "Банк ҳисобварағи", "Банк МФО"), address="Тошкент ш., Намуна кўчаси, 1", total="Жами", no_vat="ҚҚСсиз",
                head=("Т/р", "Товар (хизмат)лар номи", "Идентификация коди", "Ўлчов бирлиги", "Миқдори", "Нархи", "Етказиб бериш қиймати", "ҚҚС ставка", "ҚҚС сумма", "ҚҚСни ҳисобга олган ҳолда қиймати"),
                sign=("Раҳбар ______________", "Олдим ______________"), note="НАМУНА. ЎЙЛАБ ТОПИЛГАН МАЪЛУМОТ",
                months="январ феврал март апрел май июн июл август сентябр октябр ноябр декабр".split()),
    "ru": dict(contract="к договору № {n} от {d:02d}.{mm:02d}.{y}", number="№ {n} от {d:02d}.{mm:02d}.{y}", title="СЧЁТ-ФАКТУРА",
               parties=("Поставщик:", "Покупатель:"), tin=("Идентификационный номер поставщика (ИНН):", "Идентификационный номер покупателя (ИНН):"),
               rest=("Адрес:", "Регистрационный код плательщика НДС:", "Р/С:", "МФО:"), address="г. Ташкент, ул. Намуна, 1", total="Итого", no_vat="Без НДС",
               head=("№ п/п", "Наименование товаров (услуг)", "Идентификационный код", "Ед. изм.", "Кол-во", "Цена", "Стоимость поставки", "НДС ставка", "НДС сумма", "Стоимость с учётом НДС"),
               sign=("Руководитель ______________", "Получил ______________"), note="ОБРАЗЕЦ. ДАННЫЕ ВЫМЫШЛЕНЫ",
               months=["-"] * 12),
}


def number(value, decimals=2):
    return f"{value:,.{decimals}f}".replace(",", " ")


def draw(doc, no, day, seller, buyer, items, lang="uz", contract=("14", (1, 9, 2026)), vat=True, stacked=False, title_first=False,
         decimals=2, font=ARIAL, size=9, pad=4, total=None, note=None, extra=()):
    """items: (name, code, unit, quantity, value with VAT). day and the contract date: (day, month, year)."""
    t = TEXT[lang]
    page = doc.new_page(width=842, height=595)
    page.insert_font(fontname="f", fontfile=font)
    metric = fitz.Font(fontfile=font)

    def put(x, y, text, s=size, right=None, middle=False):
        width = metric.text_length(text, s)
        x = right - width if right else x - width / 2 if middle else x
        page.insert_text((x, y), text, fontname="f", fontsize=s)

    def fold(text, width, s):
        lines = [""]
        for word in text.split():
            candidate = (lines[-1] + " " + word).strip()
            if lines[-1] and metric.text_length(candidate, s) > width:
                lines.append(word)
            else:
                lines[-1] = candidate
        return lines

    put(0, 22, t["note"] if note is None else note, 8, right=806)
    fill = lambda key, n, d: t[key].format(n=n, d=d[0], m=t["months"][d[1] - 1], mm=d[1], y=d[2])
    heading = [(fill("contract", *contract), size), (fill("number", no, day), size), (t["title"], 13)]
    if title_first or lang == "ru":
        heading = [heading[2], heading[1], heading[0]]
    y = 38
    for text, s in heading:
        put(421, y, text, s, middle=True)
        y += 16
    y += 8

    def party(x, y, width, index, name, tin):
        lines = [f"{t['parties'][index]} {name}", f"{t['rest'][0]} {t['address']}", f"{t['tin'][index]} {tin}", f"{t['rest'][1]} 000000000000", f"{t['rest'][2]} 00000000000000000000", f"{t['rest'][3]} 00000"]
        for text in lines:
            for part in fold(text, width, size):
                put(x, y, part)
                y += size * 1.45
        return y

    if stacked:
        y = party(36, y, 760, 0, *seller) + 8
        y = party(36, y, 760, 1, *buyer) + 8
    else:
        y = max(party(36, y, 350, 0, *seller), party(436, y, 370, 1, *buyer)) + 6

    edges = [36, 60, 208, 306, 356, 402, 480, 574, 616, 700, 806]
    small = size - 2

    def row(cells, y):
        cells = [fold(str(c), b - a - 2 * pad, small) for c, a, b in zip(cells, edges, edges[1:])]
        bottom = y + max(map(len, cells)) * small * 1.3 + 5
        for i, (parts, a, b) in enumerate(zip(cells, edges, edges[1:])):
            for k, part in enumerate(parts):
                put(a + pad, y + small * 1.1 + 2 + k * small * 1.3, part, small, right=b - pad if i >= 4 and y > start else None)
            page.draw_rect((a, y, b, bottom), width=0.5)
        return bottom

    start = y
    y = row(t["head"], y)
    y = row(range(1, 11), y)
    sums = [Decimal(0)] * 3
    for i, (name, code, unit, quantity, gross) in enumerate(items, 1):
        gross = Decimal(gross)
        net = (gross / Decimal("1.12")).quantize(CENT, ROUND_HALF_UP) if vat else gross
        price = (net / Decimal(str(quantity))).quantize(CENT, ROUND_HALF_UP)
        sums = [a + b for a, b in zip(sums, (net, gross - net, gross))]
        rate, tax = ("12%", number(gross - net, decimals)) if vat else (t["no_vat"], t["no_vat"])
        if y > 500:
            page = doc.new_page(width=842, height=595)
            page.insert_font(fontname="f", fontfile=font)
            y = 40
        y = row([i, name, code, unit, quantity, number(price, decimals), number(net, decimals), rate, tax, number(gross, decimals)], y)
    y = row(["", t["total"], "", "", "", "", number(sums[0], decimals), "", number(sums[1], decimals) if vat else t["no_vat"], number(total if total is not None else sums[2], decimals)], y)
    for text in extra:
        y += 16
        put(36, y, text)
    put(36, y + 34, t["sign"][0])
    put(436, y + 34, t["sign"][1])


def save(path, *args, **options):
    doc = fitz.open()
    draw(doc, *args, **options)
    doc.subset_fonts()
    doc.save(path, garbage=4, deflate=True)
    doc.close()
