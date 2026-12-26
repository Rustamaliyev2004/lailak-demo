"""Read the ministry's expert review of a project ("Yig'ma ekspert xulosasi").

The review states who ordered the project, whether the result is positive and the approved cost.
Reviewers write the cost in many ways, in Uzbek or Russian. So a cost is accepted only if the
review's own arithmetic proves it:
  proof 1: submitted cost - reduction = approved cost,
  proof 2: the VAT written in the review is exactly 12% of the rest (15% or 20% in older reviews).
Without a proof the cost is marked as unclear, and a person reads it.
"""
from decimal import Decimal
import re

from identity import names_alike, parse_date
from project_checks import NOT_CHECKED, PASSED, QUESTION, bank_source, money, number
from texts import T

TITLE = re.compile(r"(?:yig['’‘ʻʼ`´]?ma\s+ekspert\s+xulosa|йи[ғг]ма\s+эксперт\s+хулоса|сводно\w*\s+экспертн\w+\s+заключени)\w*\s*№\s*(\d{3,8})", re.I)
APOSTROPHE = "[ʻʼ‘’`´ʹ]"
NEXT_LABEL = r"(?=\n\s*(?:Buyurtmachi|Буюртмачи|Заказчик|Bosh\s+loyiha|Бош\s+лойи|Генпроект|Litsenziya|Лицензия|Moliyalash|Молиялаш|Bosh\s+pudrat|Бош\s+пудрат|Qurilish\s+turi|Қурилиш\s+тури|Murojaat|Мурожаат|1\s*\.)|$)"
LABELS = {
    "object": r"(?:Obyekt\s+nomi|Объект\s+номи)",
    "client": r"(?:Buyurtmachi|Буюртмачи)",
    "designer": r"(?:Bosh\s+loyihachi|Бош\s+лойиҳачи)",
    "contractor": r"(?:Bosh\s+pudratchi|Бош\s+пудратчи)",
    "work_type": r"(?:Qurilish\s+turi|Қурилиш\s+тури)",
}
THOUSAND = r"(?:ming|минг|тыс)\s*\.?\s*(?:so\s*'?\s*m|сўм|сум|som)"
MILLION = r"(?:mln|млн)\s*\.?\s*(?:so\s*'?\s*m|сўм|сум|som)"
# "63 392 775.865" has decimals after the dot. Reading it as one long number is 1,000 times too much,
# and no arithmetic would show it. So dots count as separators only when there are two or more groups.
MONEY = re.compile(r"(?<![\d.,])(\d{1,3}(?: \d{3})+|\d{1,3}(?:\.\d{3}){2,}|\d{1,3}(?:\.\d{3})+(?=,)|\d+)([.,] ?\d{1,3})?\s*(" + THOUSAND + "|" + MILLION + ")", re.I)
LOWERED = re.compile(r"kamay|iqtisod|камай|иқтисод|снижен|уменьш|эконом", re.I)
RAISED = re.compile(r"ko'pay|oshir|купай|ошир|увелич", re.I)
WITHOUT_VAT = re.compile(r"QQS\)?\s*-?\s*siz|soliq(?:lar)?i?siz|ҚҚС\s*-?\s*сиз|без\s+(?:учета\s+)?НДС", re.I)
VAT_RATES = (Decimal("0.12"), Decimal("0.15"), Decimal("0.20"))
CENT = Decimal("0.02")  # In thousands of soum.


def tidy(text):
    text = re.sub("[\u00a0\u202f\u2009]", " ", text).replace("ﬁ", "fi").replace("ﬂ", "fl")
    text = re.sub("[\u00ad\u2010-\u2015\u2212]", "-", text)
    return re.sub(APOSTROPHE, "'", text)


def is_review(text):
    return bool(TITLE.search(tidy(text)))


def amounts(text):
    """Every sum in thousands of soum, with its place in the text."""
    found = []
    for match in MONEY.finditer(text):
        value = Decimal(re.sub(r"[ .]", "", match[1]) + (match[2] or "").replace(",", ".").replace(" ", ""))
        found.append((value * 1000 if re.match(MILLION, match[3], re.I) else value, match.start(), match.end()))
    return found


def by_reduction(text, sums):
    """Proof 1. The three sums stand close together: "S ... reduced by R ... set at A"."""
    proved = []
    for i, (submitted, start, _) in enumerate(sums):
        for change, where, _ in sums[i + 1:i + 4]:
            for approved, place, _ in sums[i + 1:i + 6]:
                # The approved cost is normally written last: "reduced by R and set at A".
                if not change or place - start > 900 or (approved <= change and place < where):
                    continue
                words = text[start:place + 120]
                if (LOWERED.search(words) and abs(submitted - change - approved) <= CENT) or (RAISED.search(words) and abs(submitted + change - approved) <= CENT):
                    proved.append((approved, submitted, change))
    return proved


def by_vat(sums):
    """Proof 2. The VAT is written, and it is exactly the right share of the cost."""
    values = {value for value, *_ in sums if value}
    found = {gross: vat for gross in values for vat in values
             if vat < gross and any(abs((gross - vat) * rate - vat) <= max(CENT, vat * Decimal("0.00001")) for rate in VAT_RATES)}
    return set(found) - set(found.values())  # The VAT itself is never the cost.


def approved_cost(text):
    """Return (cost in soum, True if it is proved), or (None, False)."""
    text = re.sub(r"\s+", " ", re.sub(r"\n\s*(?:Sahifa|Саҳифа|Страница)\s+\d+\s*(?=\n)", "\n", text))
    sums = amounts(text)
    if not sums:
        return None, False
    values = {value for value, *_ in sums}
    reduced = by_reduction(text, sums)
    changed = {approved for approved, *_ in reduced}
    taxed = by_vat(sums) - ({value for _, *others in reduced for value in others} - changed)
    if changed & taxed:
        chosen = changed & taxed
    elif len(changed) == 1 and len(taxed) == 1 and min(changed) - min(taxed) in values:
        # The reduced total also holds the client's own costs. The building cost is the taxed one.
        chosen = taxed
    else:
        chosen = changed or taxed
    if len(changed | taxed) > 1 and not (changed & taxed) and chosen is not taxed:
        chosen = set()
    if len(chosen) != 1:
        return max(changed | taxed or values) * 1000, False
    value = min(chosen)
    before = [text[max(0, start - 160):start] for v, start, _ in sums if v == value]
    # A cost that the review calls "without VAT" must not be compared with a budget that includes it.
    return value * 1000, value in taxed or not any(WITHOUT_VAT.search(words) for words in before)


def read(text):
    """Return the fields of a review. An unproved cost has approved_cost_ambiguous."""
    text = tidy(text)
    title = TITLE.search(text)
    if not title:
        return None
    fields = {"review_id": title[1]}
    head = text[:text.find("\n1.", title.end()) + 1 or None][:4000]
    day = re.search(r"(?:Sana|Сана|Дата)\s*:?\s*(\d{1,2})[-./](\d{1,2})[-./](\d{4})", text)
    if day:
        parsed = parse_date(".".join(day.groups()))
        if parsed:
            fields["date"] = parsed.isoformat()
    status = re.search(r"(?:Holati|Ҳолати|Статус)\s*:?\s*(ijobiy|salbiy|ижобий|салбий|положит\w*|отрицат\w*)", text, re.I)
    if status:
        fields["review_result"] = "Positive" if re.match("ijob|ижоб|полож", status[1], re.I) else "Negative"
    for key, label in LABELS.items():
        match = re.search(r"\n\s*" + label + r"\s*[-:]?\s*(.*?)" + NEXT_LABEL, head, re.S | re.I)
        value = re.sub(r"\s+", " ", match[1]).strip(" -:.") if match else ""
        if value:
            fields["review_" + key] = value.strip("«»\"“” ") if key == "object" else value
    cost, proved = approved_cost(text[title.end():])
    if cost:
        fields["approved_cost"] = str(cost.quantize(Decimal("0.01")))
        if not proved:
            fields["approved_cost_ambiguous"] = True
    term = re.search(r"(?:amal\s+qilish\s+muddati|срок\s+действия)\D{0,30}(\d)\s*(?:yil|год)", text, re.I)
    if term:
        fields["review_years"] = term[1]
    return fields


def page_of(value, pages):
    """The page where a sum (in soum) is written."""
    return next((i for i, text in enumerate(pages, 1) if any(v * 1000 == value for v, *_ in amounts(re.sub(r"\s+", " ", tidy(text))))), 1)


def check_review(report, project, documents, request, today, limits):
    """Compare the ministry's expert review with the bank's own project file."""
    group = "Expert review"
    names = ("Review result", "Review is for this borrower", "Approved cost against the bank’s budget")
    reviews = [d for d in documents if d["kind"] == "expert_review"]
    if len(reviews) != 1:
        for name in names:
            report.check(group, name, NOT_CHECKED, T("No expert review was added.") if not reviews else T("More than one expert review was added. Keep the latest one."))
        return
    d, f = reviews[0], reviews[0]["fields"]
    def source(key):
        return {"file": d["file"], "page": d["references"].get(key, {"page": 1})["page"]}
    number_text, day = f["review_id"], parse_date(f.get("date"))

    # 1. Result and age.
    valid = int(f["review_years"]) if f.get("review_years") else None
    ends = None
    if day and valid:
        ends = day.replace(year=day.year + valid, day=28 if (day.month, day.day) == (2, 29) else day.day)
    if f.get("review_result") == "Negative":
        report.find("review_negative", T("Expert review {number} is negative. Ask for a positive one before paying.", number=number_text), [source("review_result")], number=number_text)
        report.check(group, names[0], QUESTION, T("Review {number} is negative.", number=number_text))
    elif f.get("review_result") != "Positive":
        report.check(group, names[0], NOT_CHECKED, T("The result was not found in the review."))
    elif ends and ends < today:
        report.find("review_expired", T("Expert review {number} was valid until {date}. Ask for a new one.", number=number_text, date=f"{ends:%d.%m.%Y}"), [source("review_result")], number=number_text, date=f"{ends:%d.%m.%Y}")
        report.check(group, names[0], QUESTION, T("Valid until {date}.", date=f"{ends:%d.%m.%Y}"))
    else:
        report.check(group, names[0], PASSED, T("Positive, review {number} of {date}.", number=number_text, date=f"{day:%d.%m.%Y}" if day else "-"))

    # 2. The review names companies without a STIR, so this is a comparison of names.
    client, borrower = str(f.get("review_client") or ""), str(request.get("borrower") or "")
    if not client or not borrower:
        report.check(group, names[1], NOT_CHECKED, T("The client in the review or the borrower in the request is missing."))
    elif names_alike(client, borrower):
        report.check(group, names[1], PASSED, T("The client in the review is the borrower, matched by name only."))
    else:
        report.find("review_other_client", T("Expert review {number} was ordered by {client}. The borrower is {borrower}. Ask how they are connected.", number=number_text, client=client, borrower=borrower), [source("review_client")], number=number_text, client=client, borrower=borrower)
        report.check(group, names[1], QUESTION, T("The names differ."))

    # 3. The bank's budget should not be above the cost that the experts approved.
    lines = [number(row.get("budget")) for row in project.get("budget") or [] if str(row.get("line") or "").strip()]
    approved = Decimal(f["approved_cost"]) if f.get("approved_cost") else None
    if approved is None or f.get("approved_cost_ambiguous"):
        report.check(group, names[2], NOT_CHECKED, T("The approved cost could not be proved by the sums in the review. Read it on the page."))
    elif not lines or None in lines or str(project.get("currency") or "UZS").upper() != "UZS":
        report.check(group, names[2], NOT_CHECKED, T("The review approved {approved}. The bank’s budget in soum is missing.", approved=money(approved)))
    elif sum(lines) > approved:
        data = dict(number=number_text, approved=money(approved), budget=money(sum(lines)), over=money(sum(lines) - approved))
        report.find("budget_above_review", T("The bank’s budget is {budget}. Expert review {number} approved {approved}, which is {over} less. Ask what the difference covers.", **data), [source("approved_cost"), bank_source(T("budget table"))], **data)
        report.check(group, names[2], QUESTION, T("The budget is {over} above the approved cost.", over=money(sum(lines) - approved)))
    else:
        report.check(group, names[2], PASSED, T("Budget {budget}, approved cost {approved}.", budget=money(sum(lines)), approved=money(approved)))
