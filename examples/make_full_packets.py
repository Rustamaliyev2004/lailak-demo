"""Rebuild the three invented full-review packets. Needs macOS Arial and fonttools.

Every company, amount and project here is made up. Tax IDs start with 000000 so that they
cannot belong to a real firm.
"""
from pathlib import Path
import json
import shutil

import pymupdf as fitz

import official_form

HERE = Path(__file__).parent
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


# The register recalculates ratings about once a month. In it, C starts at a score of 20.
MONTHS = ("2026-01-09", "2026-02-12", "2026-03-11", "2026-04-16", "2026-05-18", "2026-06-09", "2026-07-17", "2026-08-12", "2026-09-11", "2026-10-13", "2026-11-11", "2026-12-12")
STEADY = (21.4, 21.4, 21.6, 21.6, 21.9, 22.0, 22.0, 22.1, 22.1, 22.3, 22.3, 22.4)
FELL = (21.4, 21.4, 21.6, 21.6, 21.9, 22.0, 22.0, 21.7, 21.2, 20.8, 20.3, 18.7)


def project_file(status, frame, crane, cost_to_finish, scores=STEADY):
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
CONCRETE = [("Beton M350", "00000000000000001", "m3", 480, 576_000_000), ("Yetkazib berish xizmati", "00000000000000002", "xizmat", 1, 24_000_000)]
CONCRETE_CYR = [("Бетон М350", "00000000000000001", "м3", 480, 576_000_000), ("Етказиб бериш хизмати", "00000000000000002", "хизмат", 1, 24_000_000)]
STEEL = [("Armatura A500C, 16 mm", "00000000000000003", "tonna", 25, 250_000_000)]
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
    ], project_file("In progress", (1000, 70), 0, 4250))
    # The same documents again. Only the contractor's rating is different.
    shutil.rmtree(HERE / "full_contractor", ignore_errors=True)
    shutil.copytree(HERE / "full_clean", HERE / "full_contractor")
    (HERE / "full_contractor/project.json").write_text(json.dumps(project_file("In progress", (1000, 70), 0, 4250, FELL), ensure_ascii=False, indent=2), encoding="utf-8")
