"""Rebuild the two invented full-review packets. Needs macOS Arial and fonttools.

Every company, amount and project here is made up. Tax IDs start with 000000 so that they
cannot belong to a real firm.
"""
from pathlib import Path
import json
import shutil

import pymupdf as fitz

HERE = Path(__file__).parent
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"
PROJECT = "DEMO-205"
BORROWER = ("Namuna Invest MCHJ", "000000301")
CONTRACTOR = ("Namuna Qurilish MCHJ", "000000302")


def write(path, rows):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_font(fontname="arial", fontfile=FONT)
    page.insert_text((45, 55), "LAILAK / TEST DOCUMENT", fontname="arial", fontsize=16, color=(0.07, 0.42, 0.34))
    page.insert_text((45, 78), "INVENTED DATA. NOT A REAL LOAN, COMPANY OR INVOICE", fontname="arial", fontsize=10)
    for i, (label, value) in enumerate(rows):
        y = 125 + i * 34
        page.draw_line((45, y + 10), (550, y + 10), color=(0.85, 0.9, 0.87))
        page.insert_text((45, y), f"{label}: {value}", fontname="arial", fontsize=12)
    doc.subset_fonts()
    doc.save(path, garbage=4, deflate=True)
    doc.close()


def request(path, amount, paid):
    write(path, [("Project ID", PROJECT), ("Date", "2026-12-21"), ("Borrower", BORROWER[0]), ("Borrower STIR", BORROWER[1]),
                 ("Contractor", CONTRACTOR[0]), ("Contractor STIR", CONTRACTOR[1]), ("Paid earlier", paid),
                 ("Requested amount", amount), ("Currency", "UZS")])


def invoice(path, number, day, supplier, tin, amount, lang="uz"):
    labels = {"uz": ["Loyiha ID", "Hisob-faktura raqami", "Sana", "Yetkazib beruvchi", "Yetkazib beruvchi STIR", "Xaridor", "Xaridor STIR", "Jami summa", "Valyuta"],
              "ru": ["Код проекта", "Номер счета", "Дата", "Поставщик", "ИНН поставщика", "Покупатель", "ИНН покупателя", "Итого", "Валюта"]}[lang]
    write(path, list(zip(labels, [PROJECT, number, day, supplier, tin, *CONTRACTOR, amount, "UZS"])))


def report(path):
    write(path, [("Project ID", PROJECT), ("Date", "2026-12-18"), ("Reported stage", "Building frame, floors 1 to 6 reported")])


def project_file(status, frame, crane, cost_to_finish):
    m = 1_000_000
    return {
        "note": "Invented example. This is not a record from the ministry's public map.",
        "project_id": PROJECT, "currency": "UZS", "review_date": "2026-12-25", "start_date": "2026-01-15",
        "record": {"status": status, "checked_on": "2026-12-24", "contractor": CONTRACTOR[0], "contractor_tin": CONTRACTOR[1], "deadline": "2027-10-30"},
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


BETON = "Namuna Beton MCHJ", "000000101"
METALL = "Namuna Metall MCHJ", "000000202"
if __name__ == "__main__":
    build("full_issues", [
        (request, "01_request.pdf", "1 700 000 000", "5 200 000 000"),
        (invoice, "02_invoice_beton.pdf", "NB-214", "08.12.2026", *BETON, "600 000 000"),
        (invoice, "03_invoice_beton_ru.pdf", "NB-214", "08.12.2026", "Намуна Бетон МЧЖ", BETON[1], "600 000 000", "ru"),
        (invoice, "04_invoice_metall.pdf", "NM-58", "03.12.2026", *METALL, "250 000 000"),
        (invoice, "05_invoice_metall.pdf", "NM-58A", "05.12.2026", *METALL, "250 000 000"),
        (report, "06_work_report.pdf"),
    ], project_file("Stopped", (1500, 60), 200, 4300))
    build("full_clean", [
        (request, "01_request.pdf", "1 000 000 000", "5 200 000 000"),
        (invoice, "02_invoice_beton.pdf", "NB-214", "08.12.2026", *BETON, "600 000 000"),
        (invoice, "03_invoice_metall.pdf", "NM-58", "03.12.2026", *METALL, "400 000 000"),
        (report, "04_work_report.pdf"),
    ], project_file("In progress", (1000, 70), 0, 4250))
