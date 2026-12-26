"""Rebuild the four invented full-review packets. Needs macOS Arial and fonttools.

Every company, amount and project here is made up. Tax IDs start with 000000 so that they
cannot belong to a real firm.
"""
from pathlib import Path
import json
import shutil
import sys

import pymupdf as fitz
from PIL import Image

import official_form

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from evidence import fingerprint  # noqa: E402
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"
PROJECT = "DEMO-205"
BORROWER = ("Namuna Invest MCHJ", "000000301")
CONTRACTOR = ("Namuna Qurilish MCHJ", "000000302")


def write(path, rows):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_font(fontname="arial", fontfile=FONT)
    page.insert_text((45, 55), "NAMUNA HUJJAT", fontname="arial", fontsize=16, color=(0.07, 0.42, 0.34))
    page.insert_text((45, 78), "O‘YLAB TOPILGAN MA’LUMOT. HAQIQIY KREDIT, KOMPANIYA YOKI TO‘LOV EMAS", fontname="arial", fontsize=10)
    for i, (label, value) in enumerate(rows):
        y = 125 + i * 34
        page.draw_line((45, y + 10), (550, y + 10), color=(0.85, 0.9, 0.87))
        page.insert_text((45, y), f"{label}: {value}", fontname="arial", fontsize=12)
    doc.subset_fonts()
    doc.save(path, garbage=4, deflate=True)
    doc.close()


def request(path, amount, paid):
    write(path, [("Loyiha ID", PROJECT), ("Sana", "2026-12-21"), ("Qarz oluvchi", BORROWER[0]), ("Qarz oluvchi STIR", BORROWER[1]),
                 ("Pudratchi", CONTRACTOR[0]), ("Pudratchi STIR", CONTRACTOR[1]), ("Avval to'langan", paid),
                 ("So'ralgan summa", amount), ("Valyuta", "UZS")])


def invoice(path, number, day, supplier, contract, items, lang="uz"):
    """The official form. The two companies are written in the script of the document."""
    buyer = ("«НАМУНА ҚУРИЛИШ» МЧЖ" if lang == "cyr" else "“NAMUNA QURILISH” MCHJ", CONTRACTOR[1])
    official_form.save(path, number, day, supplier, buyer, items, lang=lang, contract=contract)


def report(path):
    write(path, [("Loyiha ID", PROJECT), ("Sana", "2026-12-18"), ("Bosqich", "Bino karkasi, 1-6 qavatlar bajarilgan deb ko'rsatilgan")])


def expert_review(path, submitted, approved):
    """The wording follows the public reviews on ekspertiza.mc.uz. Sums are in thousands of soum."""
    show = lambda value: f"{value:,.3f}".replace(",", " ").replace(".", ",")
    net = approved / 1.12
    lines = [
        ("Yig‘ma ekspert xulosasi № 900001", 14), ("Holati: Ijobiy", 11), ("Sana: 12-12-2025", 11),
        ("Obyekt nomi: «Namuna ko‘p qavatli turar joy binosi»", 11), (f"Buyurtmachi: {BORROWER[0]}", 11),
        ("Bosh loyihachi: Namuna Loyiha MCHJ", 11), ("Qurilish turi: Yangi qurilish", 11), ("", 11),
        ("1. Umumiy ma’lumot. Bu hujjat Lailak dasturini ko‘rsatish uchun tayyorlangan.", 10), ("", 10),
        ("6.2. Qo‘shimcha qiymat solig‘i (QQS) bilan va buyurtmachining boshqa xarajatlarisiz", 10),
        (f"{show(submitted)} ming so‘m miqdorida taqdim etilgan smeta qiymati", 10),
        (f"{show(submitted - approved)} ming so‘mga kamaytirilib, {show(approved)} ming so‘m qilib belgilandi.", 10),
        (f"Xususan: Qurilish-montaj ishlari: {show(net)} ming so‘m. QQS: {show(approved - net)} ming so‘m.", 10), ("", 10),
        ("7. Xulosa. Hujjatlar tasdiqlashga tavsiya etiladi.", 10),
    ]
    doc = fitz.open()
    page = doc.new_page()
    page.insert_font(fontname="arial", fontfile=FONT)
    page.insert_text((45, 45), "NAMUNA HUJJAT. O‘YLAB TOPILGAN MA’LUMOT. VAZIRLIK HUJJATI EMAS", fontname="arial", fontsize=10, color=(0.07, 0.42, 0.34))
    y = 85
    for text, size in lines:
        page.insert_text((45, y), text, fontname="arial", fontsize=size)
        y += size * 1.9
    doc.subset_fonts()
    doc.save(path, garbage=4, deflate=True)
    doc.close()


def edited_invoice(path, *args):
    """An invoice whose sums were raised in a PDF editor. The editor adds the new version at the end of the file."""
    invoice(path, *args)
    doc = fitz.open(path)
    page = doc[0]
    # 26 tonnes for 260 million become 26 tonnes for 400 million.
    swaps = {"8 928 571.43": "13 736 263.74", "232 142 857.14": "357 142 857.14", "27 857 142.86": "42 857 142.86", "260 000 000.00": "400 000 000.00"}
    places = [(rect, new) for old, new in swaps.items() for rect in page.search_for(old)]
    for rect, _ in places:
        page.add_redact_annot(rect + (0, 1, 0, -1))
    page.apply_redactions(graphics=0)
    for rect, new in places:
        page.insert_text((rect.x1 - fitz.get_text_length(new, "helv", 7), rect.y1 - 2), new, fontname="helv", fontsize=7)
    doc.saveIncr()
    doc.close()


def photo(path, source, crop=None, taken=None, place=None):
    """A public domain photo. The date and the place are invented."""
    image = Image.open(HERE / "photos" / source)
    if crop:
        image = image.crop(tuple(round(v * side) for v, side in zip(crop, image.size * 2)))
    exif = Image.Exif()
    if taken:
        exif[0x8769] = {0x9003: taken}
    if place:
        degrees = lambda v: (int(v), int(v * 60 % 60), round(v * 3600 % 60, 2))
        exif[0x8825] = {1: "N", 2: degrees(place[0]), 3: "E", 4: degrees(place[1])}
    image.save(path, quality=80, exif=exif)


SITE = (41.3000, 69.2400)
# The register recalculates ratings about once a month. In it, C starts at a score of 20.
MONTHS = ("2026-01-09", "2026-02-12", "2026-03-11", "2026-04-16", "2026-05-18", "2026-06-09", "2026-07-17", "2026-08-12", "2026-09-11", "2026-10-13", "2026-11-11", "2026-12-12")
STEADY = (21.4, 21.4, 21.6, 21.6, 21.9, 22.0, 22.0, 22.1, 22.1, 22.3, 22.3, 22.4)
FELL = (21.4, 21.4, 21.6, 21.6, 21.9, 22.0, 22.0, 21.7, 21.2, 20.8, 20.3, 18.7)


def project_file(status, frame, crane, cost_to_finish, scores=STEADY, rebar_before=115):
    m = 1_000_000
    return {
        "note": "Invented example. This is not a record from the ministry's public map.",
        "project_id": PROJECT, "currency": "UZS", "review_date": "2026-12-25", "start_date": "2026-01-15",
        "record": {"status": status, "checked_on": "2026-12-24", "contractor": CONTRACTOR[0], "contractor_tin": CONTRACTOR[1], "deadline": "2027-10-30"},
        "min_rating": "C",
        "registers": {"tin": CONTRACTOR[1], "name": "“NAMUNA QURILISH” MCHJ", "viewed_on": "2026-12-24", "category": "Umumqurilish", "rated": "Yes", "bad_faith": "No", "bad_faith_from": None, "bad_faith_to": None},
        "ratings": [{"date": day, "rating": "C" if score >= 20 else "DDD", "score": score} for day, score in zip(MONTHS, scores)],
        "loan_left": 5300 * m, "own_funds_left": 0, "cost_to_finish": cost_to_finish * m,
        "budget": [
            {"line": "Poydevor", "budget": 2000 * m, "paid": 2000 * m, "request": 0, "inspected": 100},
            {"line": "Karkas", "budget": 5000 * m, "paid": 2500 * m, "request": frame[0] * m, "inspected": frame[1]},
            {"line": "Fasad va derazalar", "budget": 1500 * m, "paid": 0, "request": 0, "inspected": 0},
            {"line": "Muhandislik tarmoqlari", "budget": 1500 * m, "paid": 300 * m, "request": 0, "inspected": 20},
            {"line": "Kran va texnika", "budget": 500 * m, "paid": 400 * m, "request": crane * m, "inspected": 80},
        ],
        "site_latitude": SITE[0], "site_longitude": SITE[1],
        # Prices are without VAT, as on the "price" column of an invoice.
        "materials": [
            {"material": "Beton M350", "unit": "m3", "needed": 3600, "used_before": 1800, "price": 650_000},
            {"material": "Armatura 16 mm", "unit": "tonna", "needed": 220, "used_before": rebar_before, "price": 9_000_000},
        ],
        "earlier_photos": [{"where": "DEMO-118, request 4", "date": "2026-09-05", "fingerprint": fingerprint(Image.open(HERE / "photos/concrete_frame.jpg"))}],
        "earlier_invoices": [
            {"where": "DEMO-205, request 2", "supplier": "Namuna Beton MCHJ", "tin": "000000101", "number": "NB-187", "amount": 540 * m, "currency": "UZS", "date": "2026-10-14"},
            {"where": "DEMO-118, request 4", "supplier": "Namuna Metall MCHJ", "tin": "000000202", "number": "NM-31", "amount": 310 * m, "currency": "UZS", "date": "2026-09-02"},
        ],
    }


def build(name, files, project):
    folder = HERE / name
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    for maker, filename, *args in files:
        maker(folder / filename, *args)
    (folder / "project.json").write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")


BETON, BETON_CYR = ("“NAMUNA BETON” MCHJ", "000000101"), ("«НАМУНА БЕТОН» МЧЖ", "000000101")
METALL = "“NAMUNA METALL” MCHJ", "000000202"
BETON_CONTRACT, METALL_CONTRACT = ("14", (1, 9, 2026)), ("27", (15, 9, 2026))
# Name, invented catalogue code, unit, quantity, value with VAT.
CONCRETE = [("Beton M350", "00000000000000001", "m3", 800, 576_000_000), ("Yetkazib berish xizmati", "00000000000000002", "xizmat", 1, 24_000_000)]
CONCRETE_CYR = [("Бетон М350", "00000000000000001", "м3", 800, 576_000_000), ("Етказиб бериш хизмати", "00000000000000002", "хизмат", 1, 24_000_000)]
STEEL = [("Armatura A500C, 16 mm", "00000000000000003", "tonna", 25, 250_000_000)]
STEEL_26 = [("Armatura A500C, 16 mm", "00000000000000003", "tonna", 26, 260_000_000)]
STEEL_40 = [("Armatura A500C, 16 mm", "00000000000000003", "tonna", 40, 400_000_000)]
if __name__ == "__main__":
    build("full_issues", [
        (request, "01_request.pdf", "1 700 000 000", "5 200 000 000"),
        (invoice, "02_invoice_beton.pdf", "NB-214", (8, 12, 2026), BETON, BETON_CONTRACT, CONCRETE),
        (invoice, "03_invoice_beton_cyrillic.pdf", "NB-214", (8, 12, 2026), BETON_CYR, BETON_CONTRACT, CONCRETE_CYR, "cyr"),
        (invoice, "04_invoice_metall.pdf", "NM-58", (3, 12, 2026), METALL, METALL_CONTRACT, STEEL),
        (invoice, "05_invoice_metall.pdf", "NM-58A", (5, 12, 2026), METALL, METALL_CONTRACT, STEEL),
        (report, "06_work_report.pdf"),
    ], project_file("Stopped", (1500, 60), 200, 4300))
    build("full_clean", [
        (request, "01_request.pdf", "1 000 000 000", "5 200 000 000"),
        (invoice, "02_invoice_beton.pdf", "NB-214", (8, 12, 2026), BETON, BETON_CONTRACT, CONCRETE),
        (invoice, "03_invoice_metall.pdf", "NM-58", (3, 12, 2026), METALL, METALL_CONTRACT, STEEL_40),
        (report, "04_work_report.pdf"),
        (expert_review, "05_expert_review.pdf", 10_812_000, 10_500_000),
        (photo, "06_site_photo.jpg", "frame_with_crane.jpg", None, "2026:12:19 10:20:00", (41.3004, 69.2405)),
    ], project_file("In progress", (1000, 70), 0, 4250))
    # Every total matches here. The problems are inside the invoice lines, the files and the photo.
    build("full_files", [
        (request, "01_request.pdf", "1 000 000 000", "5 200 000 000"),
        (invoice, "02_invoice_beton.pdf", "NB-214", (8, 12, 2026), BETON, BETON_CONTRACT, CONCRETE),
        (edited_invoice, "03_invoice_metall.pdf", "NM-61", (10, 12, 2026), METALL, METALL_CONTRACT, STEEL_26),
        (report, "04_work_report.pdf"),
        (expert_review, "05_expert_review.pdf", 10_500_000, 9_900_000),
        (photo, "06_site_photo.jpg", "concrete_frame.jpg", (0.06, 0.05, 0.86, 0.85)),
    ], project_file("In progress", (1000, 70), 0, 4250, rebar_before=200))
    # The same documents again. Only the contractor's rating is different.
    shutil.rmtree(HERE / "full_contractor", ignore_errors=True)
    shutil.copytree(HERE / "full_clean", HERE / "full_contractor")
    (HERE / "full_contractor/project.json").write_text(json.dumps(project_file("In progress", (1000, 70), 0, 4250, FELL), ensure_ascii=False, indent=2), encoding="utf-8")
