"""Build prices/uzex_deals.csv from the state commodity exchange's public list of deals.

Run it on a computer in Uzbekistan once a week: python3 prices/update.py
Source: https://uzex.uz/Trade/List. The exchange asks for a link to www.uzex.uz when its data is used.
The page shows about one week. New deals are added to the file, and deals older than 60 days are dropped.
"""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
import csv
import html
import re
import sys

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))
from materials import classify, standard_unit  # noqa: E402

FILE = Path(__file__).parent / "uzex_deals.csv"
WORDS = ("арматура", "профиль", "цемент", "катанка", "бетон", "битум", "швеллер", "уголок", "щебень", "кирпич")


def cells(row):
    return [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"(?s)<td.*?</td>", row)]


def fetch(word):
    answer = requests.get("https://uzex.uz/Trade/List", params={"Search": word, "Length": 1000, "page": 1, "status": 1}, timeout=60)
    answer.raise_for_status()
    table = re.search(r"(?s)<table.*?</table>", answer.text)
    return [c for c in map(cells, re.findall(r"(?s)<tr.*?</tr>", table.group())) if len(c) >= 8] if table else []


def build(rows):
    """Keep domestic spot deals of known materials. Equal deals on one day are added together."""
    total = defaultdict(lambda: [Decimal(0), Decimal(0), 0])
    for day, _, value, _, product, quantity, unit, kind, *_ in rows:
        # A forward contract is a promise for later. Its price is not comparable.
        if kind != "внутренний" or "форвард" in product.casefold() or not classify(product):
            continue
        factor, unit = standard_unit(unit) or (None, None)
        if not unit or not Decimal(quantity) or not Decimal(value):
            continue
        d, m, y = day[:10].split("/")
        amount = Decimal(quantity) * factor
        price = (Decimal(value) / amount).quantize(Decimal(1))
        item = total[(f"{y}-{m}-{d}", product, unit, price)]
        item[0] += amount
        item[1] += Decimal(value)
        item[2] += 1
    return {k: v for k, v in total.items()}


if __name__ == "__main__":
    found = build([row for word in WORDS for row in fetch(word)])
    keep = {}
    if FILE.exists():
        for row in csv.DictReader(FILE.open(encoding="utf-8")):
            if date.fromisoformat(row["date"]) >= date.today() - timedelta(days=60):
                keep[(row["date"], row["product"], row["unit"], Decimal(row["price"]))] = [Decimal(row["quantity"]), Decimal(row["quantity"]) * Decimal(row["price"]), int(row["deals"])]
    keep.update(found)
    with FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(("date", "product", "unit", "price", "quantity", "deals"))
        for (day, product, unit, price), (quantity, _, deals) in sorted(keep.items()):
            writer.writerow((day, product, unit, price, f"{quantity:f}", deals))
    print(len(keep), "price rows,", sum(v[2] for v in keep.values()), "deals")
