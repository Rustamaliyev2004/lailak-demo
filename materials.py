"""Read the item lines of an official invoice and check price and quantity.

Price: compared with real deals on the state commodity exchange (uzex.uz), saved in prices/uzex_deals.csv.
Quantity: everything bought so far is compared with the quantity in the approved estimate.

A material that is not on the exchange list, or has fewer than two deals, is "could not check".
"""
from collections import namedtuple
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
import csv
import re

from identity import invoice_key, name_key
from project_checks import NOT_CHECKED, PASSED, QUESTION, bank_source, money, number
from texts import T

PRICES = Path(__file__).parent / "prices" / "uzex_deals.csv"
EXCHANGE = "State commodity exchange (uzex.uz)"
Reference = namedtuple("Reference", "average low high deals quantity unit first last")

UNITS = {
    "t": ("t", "tonna", "тонна", "т", "tn", "тн"), "kg": ("kg", "кг", "kilogramm", "килограмм"),
    "m3": ("m3", "м3", "мз", "т3", "тз", "m³", "м³", "kub.m", "куб.м", "куб.метр", "kub metr", "куб метр"),
    "m2": ("m2", "м2", "m²", "м²", "kv.m", "кв.м"), "m": ("m", "м", "metr", "метр", "p.m", "п.м", "пог.м"),
    "piece": ("dona", "дона", "шт", "sht", "pcs"),
}


def standard_unit(text):
    """(factor, unit). Kilograms become tonnes, so that one price list fits all invoices."""
    key = str(text or "").strip().casefold().rstrip(".")
    for unit, names in UNITS.items():
        if key in names:
            return (Decimal("0.001"), "t") if unit == "kg" else (Decimal(1), unit)
    return None


def classify(name):
    """A material and the details that change its price, for example ("rebar", "16") or ("cement", "42.5", "bag")."""
    text = str(name or "").casefold().replace(",", ".").replace("ё", "е")
    if re.search(r"арматур|armatur|периодический профиль|davriy profil|катанка|katanka", text) and not re.search(r"медн|mis |алюм|alyum|стеклопл|kompozit|композит", text):
        if re.search(r"катанка|katanka", text):
            return ("wire rod",)
        # "A500C, 16 mm", "д16мм А400", "Арматура 10 ст 35 ГС", "профиль 20-35ГС". 35ГС and А400 are not diameters.
        left = re.sub(r"[aа]\s?-?\s?[2-6]\d0\s?[cс]?|\b[aа]\s?-?\s?(?:iii|ii|i|iv|v)\b|(?:ст\.?\s*)?(?:35|25)\s?г\s?2?\s?с|ст\.?\s*\d\w*|\d{4,}\s*мм|дл\w*\s*\d+\s*\w*|uzunligi\s*\d+\s*\w*", " ", text)
        size = re.search(r"(?<!\d)(6|8|10|12|14|16|18|20|22|25|28|32|36|40)(?:\.0)?(?!\d)", left)
        return ("rebar", size[1]) if size else ("rebar",)
    if re.search(r"цемент|[cs]ement|tsement", text) and not re.search(r"плит|блок|плитк|клей|yelim|смес", text):
        # White, sulphate-resistant and oil-well cement have their own prices.
        if re.search(r"бел|oq |oq$|white|сс(?!\w)|сульфат|sulfat|пцт|тампон", text):
            return ("special cement",)
        grade = re.search(r"32\.5|42\.5|52\.5", text) or re.search(r"(?<!\d)[мm]\s?-?\s?(400|500)(?!\d)", text)
        grade = {"400": "32.5", "500": "42.5"}.get(grade[1], grade[0]) if grade and grade.lastindex else grade[0] if grade else None
        pack = "bulk" if re.search(r"навал|qadoqlanmagan|to'kma|россып|balk|sochma", text) else "bag" if re.search(r"меш|qop|қоп|тара", text) else None
        return tuple(x for x in ("cement", grade, pack) if x)
    if re.search(r"(?<!асфальто)(?<!asfalt)(?:бетон|beton)", text) and not re.search(r"асфальт|asfalt|плит|plita|блок|blok|temir-?\s?beton|железобетон|кольц|труб|завод|zavod|сва[ийя]|qozi|лоток", text):
        mark = re.search(r"(?<!\w)[мm]?\s?-?\s?(100|150|200|250|300|350|400|450|500)(?!\d)", text)
        return ("concrete", mark[1]) if mark else ("concrete",)
    if re.search(r"битум|bitum", text) and not re.search(r"эмульс|emuls|мастик|mastik|смес|qorishma|битумн\w+ (?:лист|черепиц)", text):
        return ("bitumen",)
    if re.search(r"швеллер|shveller", text):
        size = re.search(r"(?<!\d)(\d{1,2})\s?[упuypп]?(?!\d)", text)
        return ("channel", size[1]) if size else ("channel",)
    if re.search(r"уголок|ugolok|burchaklik", text):
        size = re.search(r"(?<!\d)(\d{2,3})\s?[xх*]\s?\d", text)
        return ("angle", size[1]) if size else ("angle",)
    return None


@lru_cache(maxsize=4)
def deals(path=PRICES):
    if not Path(path).exists():
        return ()
    with open(path, encoding="utf-8") as f:
        return tuple((classify(r["product"]), r["unit"], Decimal(r["price"]), Decimal(r["quantity"]), int(r["deals"]), date.fromisoformat(r["date"])) for r in csv.DictReader(f))


def reference(kind, unit, table):
    """Average, lowest and highest exchange price for one material, weighted by quantity."""
    rows = [r for r in table if r[0] and r[1] == unit and r[0][:len(kind)] == kind]
    if not rows:
        return None
    quantity = sum(r[3] for r in rows)
    return Reference((sum(r[2] * r[3] for r in rows) / quantity).quantize(Decimal(1)), min(r[2] for r in rows), max(r[2] for r in rows),
                     sum(r[4] for r in rows), quantity, unit, min(r[5] for r in rows), max(r[5] for r in rows))


LABELS = {"rebar": T("Rebar"), "wire rod": T("Wire rod"), "cement": T("Cement"), "special cement": T("Special cement"), "concrete": T("Concrete"),
          "bitumen": T("Bitumen"), "channel": T("Steel channel"), "angle": T("Steel angle")}


def label(kind):
    size = " ".join(kind[1:]).replace("bag", "").replace("bulk", "").strip()
    unit = " mm" if kind[0] in ("rebar", "angle") and size else ""
    name = LABELS[kind[0]]
    return T("{material} {size}", material=name, size=size + unit) if size else name


def plain_number(value):
    """12.500 is shown as 12.5, and 40 as 40."""
    return f"{value.normalize():f}" if value != value.to_integral_value() else f"{value:.0f}"


def find_reference(kind, unit, table):
    """The exchange price of this exact material, or of its group. Two deals are the minimum."""
    # A neighbouring size of rebar costs about the same. For steel beams it does not.
    steps = [kind[:n] for n in range(len(kind), 0, -1)] if kind[0] in ("rebar", "cement") else [kind]
    if kind[0] == "cement":
        steps = [step for step in steps if len(step) > 1]
    for step in steps:
        found = reference(step, unit, table)
        if found and found.deals >= 2:
            return step, found
    return None


def unique_invoices(documents):
    """The same invoice sent twice is one delivery."""
    seen, result = set(), []
    for d in documents:
        key = (d["fields"].get("seller_tin") or name_key(d["fields"].get("supplier")), invoice_key(d["fields"].get("invoice_id")))
        if all(key) and key in seen:
            continue
        seen.add(key)
        result.append(d)
    return result


def cost(value):
    """A unit price. Tiyin do not matter here."""
    return money(value.quantize(Decimal(1)), "UZS")


def check_materials(report, project, documents, today, limits, table=None):
    """Add the three checks to the report. Return the estimate rows with what this request adds."""
    group = "Materials"
    names = ("Item lines", "Prices", "Quantity against the estimate")
    table = deals() if table is None else table
    invoices = unique_invoices([d for d in documents if d["kind"] == "invoice"])
    formal = [d for d in invoices if d.get("form") == "official"]
    as_numbers = lambda item: {k: Decimal(v) if k in ("quantity", "price", "net", "gross") else v for k, v in item.items()}
    lines = [(d, i, as_numbers(item)) for d in formal for i, item in enumerate(d.get("items") or [], 1)]
    if not lines:
        for name in names:
            report.check(group, name, NOT_CHECKED, T("No item lines were read. They are read only on the official invoice form."))
        return []

    def source(d):
        return {"file": d["file"], "page": d["references"].get("amount", {"page": 1})["page"]}

    # 1. Quantity x price must give the value on the line.
    wrong = [(d, i, x) for d, i, x in lines if x["state"] == "wrong"]
    unread = [(d, i, x) for d, i, x in lines if x["state"] == "unread"]
    empty = [d["file"] for d in invoices if d not in formal or not d.get("items")]
    for d, i, x in wrong:
        product = (x["quantity"] * x["price"]).quantize(Decimal("0.01"))
        report.find("line_arithmetic", T("Invoice {number}, line {line} ({name}): {quantity} x {price} is {product}, but the line says {value}.", number=d["fields"].get("invoice_id", ""), line=i, name=x["name"], quantity=plain_number(x["quantity"]), price=money(x["price"]), product=money(product), value=money(x["net"])),
                    [source(d)], number=d["fields"].get("invoice_id", ""), line=i, item=x["name"], quantity=plain_number(x["quantity"]), price=money(x["price"]), product=money(product), value=money(x["net"]))
    if wrong:
        report.check(group, names[0], QUESTION, T("{n} line(s) do not add up.", n=len(wrong)))
    elif unread or empty:
        report.check(group, names[0], NOT_CHECKED, T("Not read clearly: {places}.", places=[T("{file}, line {line}", file=d["file"], line=i) for d, i, _ in unread] + empty))
    else:
        report.check(group, names[0], PASSED, T("Quantity x price gives the value on all {n} lines.", n=len(lines)))

    # What the bank's project file says about each material.
    estimate = []
    for row in project.get("materials") or []:
        name, unit = str(row.get("material") or "").strip(), standard_unit(row.get("unit"))
        if name and unit:
            scale = unit[0]
            needed, before, price = (number(row.get(k)) for k in ("needed", "used_before", "price"))
            estimate.append({"name": name, "kind": classify(name), "unit": unit[1], "needed": None if needed is None else needed * scale,
                             "before": None if before is None else before * scale, "price": None if price is None else price / scale, "now": Decimal(0), "files": []})

    def planned(kind, unit, name):
        rows = [r for r in estimate if r["unit"] == unit and (r["kind"] == kind[:len(r["kind"])] if r["kind"] and kind else name_key(r["name"]) == name_key(name))]
        return max(rows, key=lambda r: len(r["kind"] or ()), default=None)

    # 2. Price without VAT. The exchange does not say whether its prices include VAT. If they do, the real
    #    gap is even larger, so a question raised here stands in both cases.
    high, compared, missing, stale = [], [], list(empty), False
    allowed = Decimal(100 + limits["price_gap"]) / 100
    for d, i, x in lines:
        kind, unit = classify(x["name"]), standard_unit(x.get("unit"))
        row = planned(kind, unit[1], x["name"]) if unit else None
        if x["state"] != "proved":
            missing.append(x["name"] or T("line {line}", line=i))
            continue
        if not kind and not row:
            continue  # Delivery and other services have no price to compare.
        if not unit:
            missing.append(x["name"])
            continue
        price, quantity = x["price"] / unit[0], x["quantity"] * unit[0]
        if row:
            row["now"] += quantity
            row["files"].append(source(d))
        found = find_reference(kind, unit[1], table) if kind else None
        if found and (today - found[1].last).days > limits["price_age_days"]:
            found, stale = None, True
        problem, checked = None, []
        unit_name = {"m3": "m³", "m2": "m²"}.get(unit[1], unit[1])
        if found:
            step, ref = found
            days = f"{ref.first:%d.%m}-{ref.last:%d.%m.%Y}"
            checked.append(T("exchange {price}", price=cost(ref.average)))
            if price > ref.average * allowed and price > ref.high:
                problem = ("price_above_exchange", T("Invoice {number}: {name} costs {price} per {unit} without VAT. On the state exchange the average was {average} ({low} to {high}, {deals} deals, {days}). The invoice is {over} higher.", number=d["fields"].get("invoice_id", ""), name=x["name"], price=cost(price), unit=unit_name, average=cost(ref.average), low=cost(ref.low), high=cost(ref.high), deals=ref.deals, days=days, over=f"{(price / ref.average - 1) * 100:.0f}%"),
                           {"file": EXCHANGE, "page": None, "where": T("{material}, {days}", material=label(step), days=days)}, dict(average=cost(ref.average), over=f"{(price / ref.average - 1) * 100:.0f}%", days=days))
        if row and row["price"]:
            checked.append(T("estimate {price}", price=cost(row["price"])))
            if not problem and price > row["price"] * allowed:
                over = f"{(price / row['price'] - 1) * 100:.0f}%"
                problem = ("price_above_estimate", T("Invoice {number}: {name} costs {price} per {unit} without VAT. The approved estimate has {average}. The invoice is {over} higher.", number=d["fields"].get("invoice_id", ""), name=x["name"], price=cost(price), unit=unit_name, average=cost(row["price"]), over=over),
                           bank_source(T("estimate, {material}", material=row["name"])), dict(average=cost(row["price"]), over=over, days=""))
        if problem:
            code, message, second, extra = problem
            report.find(code, message, [source(d), second], number=d["fields"].get("invoice_id", ""), item=x["name"], price=cost(price), unit=unit_name, **extra)
            high.append(x["name"])
        elif checked:
            compared.append(T("{name}: {price} ({others})", name=x["name"], price=cost(price), others=checked))
        else:
            missing.append(x["name"])
    rest = T(" No price to compare: {names}.", names=missing) if missing else ""
    if high:
        report.check(group, names[1], QUESTION, T("Above the reference price: {names}.{rest}", names=high, rest=rest))
    elif missing or not compared:
        report.check(group, names[1], NOT_CHECKED, T("The saved exchange prices are too old. Update the list.") if stale else T("No price to compare: {names}.", names=missing) if missing else T("No known building material on the invoices."))
    else:
        report.check(group, names[1], PASSED, T("Without VAT. {names}.", names=compared))

    # 3. Everything bought so far must fit into the estimate.
    bought = [r for r in estimate if r["now"]]
    listed = [x["name"] for _, _, x in lines if classify(x["name"]) and not (standard_unit(x.get("unit")) and planned(classify(x["name"]), standard_unit(x["unit"])[1], x["name"]))]
    blank = [r["name"] for r in bought if r["needed"] is None or r["before"] is None]
    over = [r for r in bought if r["name"] not in blank and r["before"] + r["now"] > r["needed"]]
    # A line or an invoice that was not counted can hide a quantity, so the rest is not a pass.
    uncounted = [x["name"] or T("line {line}", line=i) for _, i, x in wrong + unread] + empty
    for r in over:
        unit_name = {"m3": "m³", "m2": "m²"}.get(r["unit"], r["unit"])
        show = lambda v: f"{plain_number(v)}\u00a0{unit_name}"
        data = dict(material=r["name"], total=show(r["before"] + r["now"]), before=show(r["before"]), now=show(r["now"]), needed=show(r["needed"]), over=show(r["before"] + r["now"] - r["needed"]))
        report.find("quantity_above_estimate", T("{material}: {before} was bought earlier and this request adds {now}. The total of {total} is above the {needed} in the approved estimate by {over}.", **data), r["files"] + [bank_source(T("estimate, {material}", material=r["name"]))], **data)
    if not estimate:
        report.check(group, names[2], NOT_CHECKED, T("No estimate quantities entered."))
    elif over:
        report.check(group, names[2], QUESTION, T("Above the estimate: {names}.", names=[r["name"] for r in over]))
    elif blank or listed or uncounted or not bought:
        report.check(group, names[2], NOT_CHECKED, T("Not in the estimate, or a quantity is missing: {names}.", names=blank + listed + uncounted) if blank or listed or uncounted else T("No material on the invoices is in the estimate."))
    else:
        report.check(group, names[2], PASSED, T("Within the estimate: {names}.", names=[f"{r['name']} {plain_number(r['before'] + r['now'])}/{plain_number(r['needed'])}" for r in bought]))
    return estimate
