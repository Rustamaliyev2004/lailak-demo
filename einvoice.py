"""Read the official Uzbek invoice form (hisobvaraq-faktura).

The form is annex 1 to the invoice regulation: https://lex.uz/uz/docs/-4948595
It differs from the labelled test documents in four ways:
  - the seller and the buyer stand side by side,
  - the invoice number is inside a sentence: "2026-yil “05” oktabr dagi 214-son",
  - the total is in the "Jami" row of a table,
  - there is no project ID. The buyer's STIR and the contract number link it to a project.

So this file works with words and their positions on the page. It never guesses: a total is
used only if the numbers on the form confirm it. Otherwise it is marked for a person to check.
"""
from collections import namedtuple
from datetime import date
from decimal import Decimal
import re

from identity import tax_id

Word = namedtuple("Word", "x0 y0 x1 y1 text page part", defaults=(None,))

SELLER = ("yetkazib beruvchi", "етказиб берувчи", "поставщик", "продавец")
BUYER = ("sotib oluvchi", "сотиб олувчи", "xaridor", "харидор", "покупатель")
# "Hisob-faktura raqami: 214" is a label in the test documents, not the title of the form.
# Scan readers often write ҳ, қ, ғ and ў as х, к, г and у.
TITLE = re.compile(r"(?<!\w)(?:hisobvaraq|[ҳх]исобвара[қк]|(?:hisob|[ҳх]исоб|сч[её]т)\s*-\s*(?:faktura|фактура))(?!\w)(?!\s*(?::|raqami|ра[қк]ами))", re.I)
TOTAL = re.compile(r"^(?:jami|жами|итого|всего)(?!\w)", re.I)
TABLE_HEAD = re.compile(r"(?:^|\s)(?:t/r|т/р|№\s*п/п)(?!\w)|(?:lar|лар)\s+(?:nomi|номи)(?!\w)|наименование\s+(?:товар|работ|услуг|продукц)", re.I)
# The separate form for state-funded building work. Its totals are per year and per month.
WORKS_FORM = re.compile(r"normativ\s+shifr|норматив\s+шифр|shnq|шнқ", re.I)
AFTER_NAME = re.compile(r"^(?:manzil|манзил|адрес|yetkazib beruvchining|етказиб берувчининг|sotib oluvchining|сотиб олувчининг|identifikatsiya|идентификаци|raqami|ра[қк]ами|\(?(?:stir|стир|инн|inn)|qqs|[қк][қк]с|регистрационный|bank|банк|р/с|h/r|mfo|мфо)", re.I)
TIN = re.compile(r"(?:stir|стир|инн|inn|jshshir|жшшир|пинфл)(?:\s*/\s*\w+)?\s*\)?\s*:?\s*_*\s*(\d{14}(?!\d)|\d{9}(?!\d)|\d[\d ]{3,16}\d)", re.I)

CENT = Decimal("0.02")
MONTHS = [("yanvar", "январ"), ("fevral", "феврал"), ("mart", "март"), ("aprel", "апрел"), ("may", "май", "мая"),
          ("iyun", "июн"), ("iyul", "июл"), ("avgust", "август"), ("sentabr", "sentyabr", "сентябр"),
          ("oktabr", "oktyabr", "октябр"), ("noyabr", "ноябр"), ("dekabr", "декабр")]
MONTH = "(" + "|".join(name for names in MONTHS for name in names) + r")\w*"
DATES = [
    (re.compile(r"(\d{4})\s*-?\s*(?:yil|йил)\w*\s*,?\s*[\"']?\s*(\d{1,2})\s*[\"']?\s*-?\s*" + MONTH, re.I), "ydm"),
    (re.compile(r"[\"']?(\d{1,2})[\"']?\s*-?\s*" + MONTH + r"\s*,?\s*(\d{4})", re.I), "dmy"),
    (re.compile(r"(?<!\d)(\d{1,2})[./](\d{1,2})[./](\d{4})(?!\d)"), "dmy"),
    (re.compile(r"(?<![\d<])(\d{4})-(\d{2})-(\d{2})(?!\d)"), "ymd"),
]
NUMBER = r"([\w/.\-]*?\d[\w/.\-]*?)"
SIGN = r"(?:№|(?<!\w)N[o°º]\.?(?!\w)|#)"
OF = r"(?:\s*-?\s*(?:yildagi|йилдаги|dagi|даги|dan|дан|yil|йил|г\.?|года?)(?!\w))*"
SON = r"\s*-?\s*(?:son|[cс][oо0][nнh])(?:li|ли)?(?!\w)"  # A scan reader can mix the two alphabets.
DAY = r"<(\d{4}-\d\d-\d\d)>"
# "14-son shartnomaga" points back to the number. "Shartnoma № 14" and "к договору № 14" point forward.
BACK = r"(?:shartnoma|шартнома)\w*"
FORWARD = r"(?:shartnoma(?:si)?|шартнома(?:си)?|договор\w*)(?!\w)"
CONTRACT = [
    re.compile(DAY + OF + rf"\s*{SIGN}?\s*" + NUMBER + SON + r"\s+" + BACK, re.I),
    re.compile(FORWARD + rf"\s*(?:raqami|рақами)?\s*:?\s*{SIGN}?\s*" + NUMBER + r"(?:\s*,?\s*(?:от)?\s*" + DAY + r"|(?=[\s,;]|$))", re.I),
    re.compile(rf"{SIGN}?\s*" + NUMBER + rf"(?:{SON})?\s*,?\s*" + DAY + OF + r"\s*" + BACK, re.I),
]
INVOICE = [
    re.compile(DAY + OF + rf"\s*{SIGN}?\s*" + NUMBER + SON, re.I),
    re.compile(rf"{SIGN}\s*" + NUMBER + r"(?=[\s,;<]|$)", re.I),
]


def tidy(text):
    text = re.sub("[\u00ad\u2010-\u2015\u2212]", "-", str(text)).replace("\u00a0", " ").replace("\u202f", " ")
    text = re.sub("[“”„«»]", '"', text)
    text = re.sub(r"(?<!\w)N[º°](?=\s*\d)", "№", text)  # One reader writes № in this way.
    return re.sub("[ʻʼ‘’`´]", "'", text)


def pdf_words(page, number=1):
    """Words of one PyMuPDF page with embedded text."""
    return [Word(x0, y0, x1, y1, tidy(text), number) for x0, y0, x1, y1, text, *_ in page.get_text("words")]


def scan_words(regions, page=1, width=1, height=1):
    """Words of a scanned page in pixels.

    Tesseract gives a box for every word. Apple Vision gives a box for a whole line, measured
    from the bottom left as a share of the page. Such a line is cut by character count.
    """
    words = []
    for index, region in enumerate(regions):
        for part in region.get("words") or [region]:
            x0, y0, x1, y1 = part["bbox"]
            if region.get("bbox_units") != "pixels":
                x0, y0, x1, y1 = x0 * width, (1 - y0 - y1) * height, (x0 + x1) * width, (1 - y0) * height
            text = tidy(part["text"])
            step = (x1 - x0) / max(len(text), 1)
            for match in re.finditer(r"\S+", text):
                words.append(Word(x0 + match.start() * step, y0, x0 + match.end() * step, y1, match.group(), page, (page, index)))
    return words


def stack(pages):
    """Place the pages below each other. Each item is (words, page height)."""
    words, shift = [], 0
    for page_words, height in pages:
        words += [word._replace(y0=word.y0 + shift, y1=word.y1 + shift) for word in page_words]
        shift += height
    return words


def rows_of(words):
    """Group words that stand on one line, from top to bottom and left to right."""
    rows = []
    for word in sorted(words, key=lambda w: (w.y0 + w.y1) / 2):
        middle = (word.y0 + word.y1) / 2
        height = word.y1 - word.y0
        if rows and not re.search(r"\w", word.text):
            height = max(height, rows[-1][1][0].y1 - rows[-1][1][0].y0)  # A dash has a very low box.
        if rows and abs(middle - rows[-1][0]) <= 0.45 * height:
            rows[-1][1].append(word)
        else:
            rows.append([middle, [word]])
    return [sorted(row, key=lambda w: w.x0) for _, row in rows]


def line(row):
    return " ".join(w.text for w in row)


def find_label(rows, labels):
    """The first word of a label such as "Yetkazib beruvchi", but not of "Yetkazib beruvchining"."""
    for index, row in enumerate(rows):
        for label in labels:
            # "Yetkazib beruvchi toifasi" is the supplier's category, not its name.
            match = re.search(r"(?<!\w)" + label.replace(" ", r"\s+") + r"(?!\w)(?!\s*(?:toifa|тоифа|катег))", line(row), re.I)
            if match:
                word = line(row)[:match.start()].count(" ")
                return index, row[word], label
    return None


def mark_dates(text):
    """Write every date as <2026-10-05>, so that one pattern can find them all."""
    def month(value):
        return next((i for i, names in enumerate(MONTHS, 1) if value.casefold().startswith(names)), 0) if not value.isdigit() else int(value)

    for pattern, order in DATES:
        def swap(match):
            part = dict(zip(order, match.groups()))
            try:
                return f" <{date(int(part['y']), month(part['m']), int(part['d'])).isoformat()}> "
            except ValueError:
                return match.group()
        text = pattern.sub(swap, text)
    return re.sub(r"\s+", " ", text)


def repair_day(text):
    """A scan reader can write «01» as к01э, and 07 as O7. The month next to it shows that this is a day."""
    pattern = r"((?:yil|йил)\w*\s*,?\s*)[\"'кkвb<(]*\s*([0-9OoОо]{1,2})\s*[\"'эз>)]*\s*-?\s*(?=" + MONTH + ")"
    return re.sub(pattern, lambda m: m[1] + re.sub("[OoОо]", "0", m[2]) + " ", text, flags=re.I)


def read_heading(text):
    """Invoice number and date, contract number and date. Several different answers mean "unclear"."""
    text, fields = mark_dates(repair_day(text)), {}
    for pattern in CONTRACT:
        match = pattern.search(text)
        if match:
            groups = [g for g in match.groups() if g]
            day = next((g for g in groups if re.fullmatch(r"\d{4}-\d\d-\d\d", g)), None)
            fields["contract"] = next(g for g in groups if g != day).strip("-.")
            if day:
                fields["contract_date"] = day
            text = text[:match.start()] + " " + text[match.end():]
            break
    for pattern in INVOICE:
        numbers = {match.groups()[-1].strip("-.") for match in pattern.finditer(text)}
        if numbers:
            fields["invoice_id"] = sorted(numbers)[0]
            if len(numbers) > 1:
                fields["invoice_id_ambiguous"] = True
            break
    days = set(re.findall(DAY, text))
    if days:
        fields["date"] = sorted(days)[0]
        if len(days) > 1:
            fields["date_ambiguous"] = True
    return fields


def read_company(words, labels):
    """Name and STIR from the words that belong to one company."""
    lines = [line(row) for row in rows_of(words)]
    name = []
    for text in lines:
        if not name:
            for label in labels:
                match = re.match(re.escape(label) + r"(?!\w)\s*:?\s*(.*)$", text, re.I)
                if match:
                    name = [match.group(1)]
                    break
        elif AFTER_NAME.match(text):
            break
        else:
            name.append(text)
    name = re.sub(r"\s+", " ", re.sub(r"_+", " ", " ".join(name)))
    name = re.sub(r"^[^\w\"']+", "", name).strip()
    match = TIN.search(" ".join(lines))
    return name, match.group(1) if match else None


def amounts(row):
    """Return (money values in one table row, whether every number was separated clearly).

    "107 142 857.00" is three words but one number. The gap between the words decides. A gap that
    could be a space or a column border makes the row unclear.
    """
    cells, clear = [], True
    for word in row:
        if word.part is not None:
            # A leftover piece of a table line can stick to a number.
            word = word._replace(text=word.text.strip("|_"))
            if not word.text:
                continue
        # A scan can lose a narrow space: "1214 137 500.00". Every total still needs a second proof.
        lead = r"\d{1,6}(?: \d{3})*" if word.part is not None else r"\d{1,3}(?: \d{3})*"
        if cells and re.fullmatch(r"\d{3}(?:[.,]\d{1,2})?", word.text) and re.fullmatch(lead, cells[-1][0]):
            last = cells[-1][1]
            gap = (word.x0 - last.x1) / ((word.x1 - word.x0) / len(word.text))
            if gap < 0.75 or (gap < 1.5 and word.part is not None and word.part == last.part):
                cells[-1] = [cells[-1][0] + " " + word.text, word]
                continue
            clear = clear and gap > 2
        cells.append([word.text, word])
    values = []
    for text, _ in cells:
        text = text.replace(" ", "")
        if re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?", text):
            text = text.replace(",", "")
        elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d{1,2}", text):
            text = text.replace(".", "")
        text = text.replace(",", ".")
        if re.fullmatch(r"\d+(?:\.\d{1,2})?", text):
            values.append(Decimal(text))
    return values, clear


def column_numbers(row):
    """The row 1, 2, 3 ... under the header. A scan can lose some of its numbers."""
    return all(re.fullmatch(r"\d{1,2}[.)]?|\||[a-zа-я]", w.text, re.I) for w in row) and sum(w.text[0].isdigit() for w in row) >= 4


def before_words(row):
    """Leave out the sum in words: "207000,00 (ikki yuz yetti ming so'm 00 tiyin)"."""
    return row[:next((i for i, w in enumerate(row) if i and w.text.startswith("(")), len(row))]


def split_sum(values):
    """(value, VAT) if they add up to the last number, (total, 0) without VAT, else None."""
    total, before = values[-1], values[:-1]
    for i, a in enumerate(before):
        for b in before[i + 1:]:
            if a >= b and abs(a + b - total) <= CENT:
                return a, b
    return (total, Decimal(0)) if total in before else None


def read_total(rows, start):
    """The "Jami" row. Its last number is the value with VAT, and it needs a second proof.

    Proof 1: in the same row, value + VAT = value with VAT.
    Proof 2: the item rows, each proved in the same way, add up to it.
    """
    rows = [before_words(row) if TOTAL.match(line(row).strip(' :"')) else row for row in rows]
    found = [i for i in range(start, len(rows)) if TOTAL.match(line(rows[i]).strip(' :"')) and amounts(rows[i])[0]]
    if not found:
        return None
    values, clear = amounts(rows[found[0]])
    if not clear:
        return None
    total, split = values[-1], split_sum(values)
    items, order = [], []
    for row in rows[start:found[0]]:
        numbers, good = amounts(row)
        # The form has a row of column numbers under the header. It is not an item.
        if not re.fullmatch(r"\d{1,3}\.?", row[0].text) or len(numbers) < 4 or column_numbers(row):
            continue
        order.append(int(row[0].text.strip(".")))
        items.append((numbers[-1], good and split_sum(numbers[1:])))
    # A scan can lose a row. The items are used only if they are numbered 1, 2, 3 without a gap.
    items_proved = bool(items) and order == list(range(1, len(items) + 1)) and all(proof for _, proof in items)
    items_agree = abs(sum(value for value, _ in items) - total) <= CENT * max(len(items), 1)
    one_total = len({amounts(rows[i])[0][-1] for i in found}) == 1
    sure = one_total and (items_agree if items_proved else bool(split))
    return {"total": total, "sure": sure, "split": split, "page": rows[found[0]][0].page}


def read_items(words):
    """The item lines of the form: name, unit, quantity, price without VAT, value without VAT, value with VAT.

    A line is "proved" if value + VAT = value with VAT, and quantity x price = value. A line with clear
    embedded numbers that fails the second rule is "wrong". Everything else is only "unread".
    """
    rows = rows_of(words)
    head = next((i for i, row in enumerate(rows) if TABLE_HEAD.search(line(row))), None)
    if head is None:
        return []
    items, name_end = [], None
    for row in rows[head:]:
        if TOTAL.match(line(row).strip(' :"')) and amounts(row)[0]:
            break
        numbers, clear = amounts(row)
        numbered = re.fullmatch(r"\d{1,3}\.?", row[0].text) and len(numbers) >= 4 and not column_numbers(row)
        if not numbered:
            # The rest of a long name stands under its first line.
            if items and name_end and all(w.x1 <= name_end + 2 and w.x0 >= items[-1]["x"] - 5 for w in row):
                items[-1]["name"] += " " + line(row)
            continue
        code = next((i for i, w in enumerate(row[1:], 1) if re.fullmatch(r"\d{8,}", w.text)), None)
        if code:
            unit = next((i for i, w in enumerate(row[1:], 1) if i > code and re.search(r"[^\W\d]", w.text)), None)
        else:
            # Some programs leave the code column out. The unit is then the word just before the first quantity.
            unit = next((i for i in range(len(row) - 2, 1, -1) if re.search(r"[^\W\d]", row[i].text) and re.match(r"\d", row[i + 1].text)), None)
            code = unit
        if not code or not unit or code == 1:
            items.append({"name": line(row[1:code]) if code and code > 1 else "", "state": "unread", "x": row[1].x0})
            name_end = row[code].x0 if code else None
            continue
        name_end = row[code].x0
        first = next((i for i in range(unit, len(row)) if re.match(r"\d", row[i].text) and i > unit), None)
        item = {"name": line(row[1:code]), "unit": line(row[unit:first]) if first else row[unit].text, "state": "unread", "x": row[1].x0}
        items.append(item)
        if not first:
            continue
        values, clear = amounts(row[first:])
        split = split_sum(values) if values else None
        if not split:
            continue
        net = split[0]
        # "12.500" can be a quantity of 12.5 or of 12500. The product shows which one is right.
        raw = row[first].text.replace(",", ".")
        quantities = [Decimal(raw)] if re.fullmatch(r"\d+\.\d{1,6}", raw) else []
        quantities += [v for v in values[:1] if v not in quantities]
        if re.fullmatch(r"\d{1,3}\.\d{3}", raw):
            quantities.append(Decimal(raw.replace(".", "")))
        good = [(q, p) for q in quantities for p in values[:-1] if q > 0 and abs(q * p - net) <= q * Decimal("0.006") + CENT]
        if good and clear:
            quantity, price = next(((q, p) for q, p in good if p != net or q == 1), good[0])
            item.update(state="proved", quantity=quantity, price=price, net=net, gross=values[-1])
        elif clear and row[0].part is None and len(values) == (5 if split[1] else 4) and values[0] == quantities[0]:
            item.update(state="wrong", quantity=values[0], price=values[1], net=net, gross=values[-1])
    for item in items:
        item.pop("x")
        item["name"] = re.sub(r"\s+", " ", item["name"]).strip()
    return items


def read_invoice(words):
    """Return (fields, page of each field), or None if this is not the official form.

    A total that cannot be read is left out. A total that cannot be proved is marked as unclear.
    """
    rows = rows_of(words)
    seller, buyer = find_label(rows, SELLER), find_label(rows, BUYER)
    titles = [i for i, row in enumerate(rows) if TITLE.search(line(row)) and len(line(row)) < 90]
    if not seller or not buyer or not titles:
        return None
    top, low = sorted((seller[0], buyer[0]))
    head = next((i for i in range(low, len(rows)) if TABLE_HEAD.search(line(rows[i]))), None)
    if titles[0] > top or head is None:
        return None

    fields = read_heading(" ".join(line(row) for row in rows[:top]))
    block = [word for row in rows[top:head] for word in row]
    height = seller[1].y1 - seller[1].y0
    if low - top <= 2 and abs(seller[1].x0 - buyer[1].x0) > 5 * height:
        left, right = sorted((seller, buyer), key=lambda found: found[1].x0)
        edge = right[1].x0 - height / 2
        parts = {left[2]: [w for w in block if w.x0 < edge], right[2]: [w for w in block if w.x0 >= edge]}
    else:
        first, last = sorted((seller, buyer), key=lambda found: found[0])
        edge = last[1].y0 - 0.3 * height
        parts = {first[2]: [w for w in block if w.y0 < edge], last[2]: [w for w in block if w.y0 >= edge]}
    for role, key, labels, label in (("supplier", "seller_tin", SELLER, seller[2]), ("buyer", "buyer_tin", BUYER, buyer[2])):
        name, tin = read_company(parts[label], labels)
        if name:
            fields[role] = name
        if tin:
            fields[key] = tax_id(tin) or tin
            if not tax_id(tin):
                fields[key + "_invalid"] = True

    # Point 8 of the regulation: the amounts are in soum.
    fields["currency"] = "UZS"
    # Another invoice in the same file starts with another title and another seller.
    second = any(i > low and find_label(rows[i:], SELLER) for i in titles)
    total = read_total(rows, head)
    if total:
        fields["amount_raw"] = str(total["total"])
        fields["amount"] = str(total["total"].quantize(Decimal("0.01")))
        if total["split"] and total["sure"]:
            fields["amount_before_vat"], fields["vat"] = (str(value.quantize(Decimal("0.01"))) for value in total["split"])
        if second or not total["sure"] or any(WORKS_FORM.search(line(row)) for row in rows):
            fields["amount_ambiguous"] = True
    if second:
        fields["invoice_id_ambiguous"] = True
    first_page = rows[top][0].page
    return fields, {key: total["page"] if key.startswith("amount") or key == "vat" else first_page for key in fields}
