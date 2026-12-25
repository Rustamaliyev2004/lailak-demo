"""Decide whether two records name the same company, invoice or date.

A tax ID (STIR/INN) decides when both records have one. Names are only a fallback.
"""
from datetime import date
from difflib import SequenceMatcher
import re

CYRILLIC = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "j", "з": "z",
    "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
    "с": "s", "т": "t", "у": "u", "ф": "f", "х": "h", "ц": "s", "ч": "ch", "ш": "sh", "щ": "sh",
    "ъ": "", "ы": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya", "ў": "o", "қ": "k", "ғ": "g", "ҳ": "h",
}
# Uzbek Latin letters written with a diacritic in newer texts.
NEW_LATIN = {"ş": "sh", "ç": "ch", "ö": "o", "ğ": "g", "õ": "o", "ḡ": "g"}
LEGAL_FORMS = [
    "mas'uliyati cheklangan jamiyati", "mas'uliyati cheklangan jamiyat",
    "масъулияти чекланган жамияти", "масъулияти чекланган жамият",
    "общество с ограниченной ответственностью", "limited liability company",
    "aksiyadorlik jamiyati", "акциядорлик жамияти", "акционерное общество",
    "xususiy korxona", "хусусий корхона", "частное предприятие",
    "mchj", "мчж", "ооо", "ooo", "llc", "ltd", "aj", "аж", "ао", "jsc", "xk", "хк", "чп", "yatt", "ятт", "ип",
]
# Cyrillic capitals that look the same as Latin ones, used in invoice numbers.
LOOKALIKES = str.maketrans("АВЕКМНОРСТУХ", "ABEKMHOPCTYX")


def tax_id(value):
    """Return 9 digits (company STIR) or 14 digits (PINFL), else None."""
    digits = re.sub(r"[\s\u00a0\u202f-]", "", str(value or ""))
    return digits if re.fullmatch(r"\d{9}|\d{14}", digits) else None


def name_key(value):
    """One spelling for Cyrillic, Latin and newer Latin versions of a company name."""
    text = str(value or "").casefold()
    text = re.sub("[ʻʼ‘’`´]", "'", text)
    text = re.sub(r"[\"«»“”„.,()]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    for form in LEGAL_FORMS:
        text = re.sub(r"(?<!\w)" + re.escape(form) + r"(?!\w)", " ", text)
    text = "".join(CYRILLIC.get(ch, NEW_LATIN.get(ch, ch)) for ch in text)
    text = text.replace("'", "").replace("kh", "h").replace("zh", "j").replace("ts", "s")
    text = text.replace("x", "h").replace("q", "k").replace("w", "v")
    text = re.sub(r"y([aeou])", r"\1", text)  # Плюс gives plyus; Latin spelling is plus
    text = re.sub(r"[^a-z0-9]", "", text)
    return re.sub(r"([a-z])\1+", r"\1", text)


def names_alike(a, b):
    a, b = name_key(a), name_key(b)
    return bool(a and b) and (a == b or SequenceMatcher(None, a, b).ratio() >= 0.75)


def invoice_key(value):
    """INV-101, inv 101 and INV0101 become the same key. 1-11 and 11-1 stay different."""
    text = str(value or "").upper().translate(LOOKALIKES)
    parts = re.findall(r"[A-ZА-ЯЎҚҒҲЁ]+|\d+", text)
    return "-".join(p.lstrip("0") or "0" if p.isdigit() else p for p in parts)


def invoice_base(value):
    """Drop a short letter suffix after the number: INV-7A gives the key of INV-7."""
    return re.sub(r"(?<=\d)-[A-ZА-Я]{1,2}$", "", invoice_key(value))


def parse_date(value):
    """Accept 2026-10-01 and 01.10.2026. Anything else stays unverified."""
    text = re.sub(r"\s*(yil|y\.?|й\.?|г\.?|год)$", "", str(value or "").strip(), flags=re.I)
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            return date.fromisoformat(text)
        match = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", text)
        if match:
            day, month, year = map(int, match.groups())
            return date(year, month, day)
    except ValueError:
        return None
    return None


def same_company(a, b):
    """Return 'tax_id', 'name', 'conflict' or None for two {'tin', 'supplier'} records."""
    tin_a, tin_b = a.get("tin"), b.get("tin")
    exact_name = bool(name_key(a.get("supplier"))) and name_key(a.get("supplier")) == name_key(b.get("supplier"))
    if tin_a and tin_b:
        if tin_a == tin_b:
            return "tax_id"
        return "conflict" if exact_name else None
    return "name" if exact_name else None


def compare_invoices(a, b, days=7):
    """Compare two invoice records. Return (kind, basis) or None.

    Records hold supplier, tin, number, amount (Decimal or None), currency and date (date or None).
    """
    basis = same_company(a, b)
    if not basis or not a.get("number") or not b.get("number"):
        return None
    same_number = invoice_key(a["number"]) == invoice_key(b["number"])
    if basis == "conflict":
        return ("tax_id_conflict", basis) if same_number else None
    if same_number:
        return "repeated_invoice", basis
    same_amount = (
        a.get("amount") is not None and a.get("amount") == b.get("amount")
        and (not a.get("currency") or not b.get("currency") or a["currency"] == b["currency"])
    )
    if not same_amount:
        return None
    close = a.get("date") and b.get("date") and abs((a["date"] - b["date"]).days) <= days
    if close or invoice_base(a["number"]) == invoice_base(b["number"]):
        return "possible_repeat", basis
    return None
