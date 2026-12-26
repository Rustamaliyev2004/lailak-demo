"""Run from the app folder: python3 -m unittest discover tests"""
import ast
import copy
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "examples")]
from engine import extract, next_project, parse_text, review
from identity import compare_invoices, invoice_key, name_key, parse_date, tax_id
from project_checks import NOT_CHECKED, PASSED, QUESTION, clean_project
import contractor
import einvoice
import evidence
import expert_review
import letter
import materials
from texts import T, translate
from uzbek import UZ

TODAY = date(2026, 12, 25)
CLEAN = json.loads((ROOT / "examples/full_clean/project.json").read_text(encoding="utf-8"))
DOCS = {name: [extract(p) for p in sorted((ROOT / "examples" / name).iterdir()) if p.suffix != ".json"] for name in ("full_clean", "full_issues", "full_files")}
FILES = json.loads((ROOT / "examples/full_files/project.json").read_text(encoding="utf-8"))
FELL = json.loads((ROOT / "examples/full_contractor/project.json").read_text(encoding="utf-8"))


def doc(name, kind, **fields):
    return {"file": name, "kind": kind, "fields": fields, "references": {}, "pages": []}


def invoice(name, number, amount="100.00", supplier="Beton Plus MCHJ", day="2026-10-01", **more):
    return doc(name, "invoice", project_id="P", invoice_id=number, date=day, supplier=supplier, amount=amount, currency="UZS", **more)


def request(amount, **more):
    return doc("request.pdf", "request", project_id="P", date="2026-10-05", requested_amount=amount, currency="UZS", **more)


def codes(result):
    return [f["code"] for f in result["findings"]]


def result_of(result, check):
    return next(c["result"] for c in result["checks"] if c["check"] == check)


def with_project(**changes):
    """The clean packet with one part of the project file changed."""
    project = copy.deepcopy(CLEAN)
    for key, value in changes.items():
        if key in ("record", "registers"):
            project[key].update(value)
        elif key == "row":
            project["budget"][value[0]].update(value[1])
        else:
            project[key] = value
    return review(DOCS["full_clean"], project, today=TODAY)


def with_doc(kind, fields=None, photo=None, items=None):
    """The clean packet with one document changed. `items` changes the first lines of the first invoice."""
    documents = copy.deepcopy(DOCS["full_clean"])
    chosen = next(d for d in documents if d["kind"] == kind)
    chosen["fields"].update(fields or {})
    if photo:
        chosen["photo"].update(photo)
    for line, change in zip(chosen["items"], items or []):
        line.update(change)
    return review(documents, CLEAN, today=TODAY)


def with_estimate(change, row=0):
    project = copy.deepcopy(CLEAN)
    project["materials"][row].update(change)
    return review(DOCS["full_clean"], project, today=TODAY)


class Identity(unittest.TestCase):
    def test_names(self):
        for a, b in [("Beton Plus MCHJ", "Бетон Плюс МЧЖ"), ("Beton Plus MCHJ", "«Beton Plus» LLC"), ("Sho'rtan Qurilish", "Шўртан Қурилиш"), ("Oʻzbek Savdo", "O'zbek Savdo")]:
            self.assertEqual(name_key(a), name_key(b), (a, b))
        for a, b in [("Beton Plus", "Beton Prime"), ("Orion Beton", "Sahro Beton")]:
            self.assertNotEqual(name_key(a), name_key(b))

    def test_numbers_ids_dates(self):
        self.assertEqual(invoice_key("INV-101"), invoice_key("inv 0101"))
        self.assertNotEqual(invoice_key("1-11"), invoice_key("11-1"))
        self.assertEqual(tax_id("000 000 101"), "000000101")
        self.assertIsNone(tax_id("12345678"))
        self.assertEqual(parse_date("01.10.2026"), date(2026, 10, 1))
        self.assertIsNone(parse_date("31.02.2026"))
        self.assertIsNone(parse_date("10/01/2026"))

    def test_tax_id_decides(self):
        base = {"supplier": "Beton Plus", "tin": "000000101", "number": "7", "amount": Decimal(5), "currency": "UZS", "date": TODAY}
        self.assertEqual(compare_invoices(base, {**base, "supplier": "Other name"}), ("repeated_invoice", "tax_id"))
        self.assertEqual(compare_invoices(base, {**base, "tin": "000000102"}), ("tax_id_conflict", "conflict"))
        self.assertIsNone(compare_invoices(base, {**base, "tin": "000000102", "supplier": "Other name"}))
        self.assertEqual(compare_invoices(base, {**base, "tin": None}), ("repeated_invoice", "name"))

    def test_near_repeat(self):
        base = {"supplier": "Beton Plus", "tin": "000000101", "number": "7", "amount": Decimal(5), "currency": "UZS", "date": TODAY}
        self.assertEqual(compare_invoices(base, {**base, "number": "8"})[0], "possible_repeat")
        self.assertIsNone(compare_invoices(base, {**base, "number": "8", "amount": Decimal(6)}))
        self.assertIsNone(compare_invoices(base, {**base, "number": "8", "date": date(2026, 11, 1)}))


class Reading(unittest.TestCase):
    def test_bare_tax_id_follows_the_name(self):
        fields = parse_text("Yetkazib beruvchi: A MCHJ\nSTIR: 000000101\nXaridor: B MCHJ\nSTIR: 000000302")
        self.assertEqual((fields["seller_tin"], fields["buyer_tin"]), ("000000101", "000000302"))

    def test_unclear_layout_is_left_unread(self):
        fields = parse_text("STIR: 000000101\nYetkazib beruvchi: A MCHJ\nSTIR: 000000302\nXaridor: B MCHJ")
        self.assertNotIn("seller_tin", fields)

    def test_invalid_tax_id_is_flagged(self):
        r = review([request("100.00"), invoice("a", "1", seller_tin="12345", seller_tin_invalid=True)], today=TODAY)
        self.assertIn("tax_id_invalid", codes(r))


class Companies(unittest.TestCase):
    def test_two_names_one_tax_id(self):
        r = review([request("200.00"), invoice("a", "1", seller_tin="000000101"), invoice("b", "9", seller_tin="000000101", supplier="Sahro Savdo", day="2026-08-01")], today=TODAY)
        self.assertEqual(codes(r), ["tax_id_name_mismatch"])

    def test_buyer(self):
        r = review([request("100.00", borrower_tin="000000301"), invoice("a", "1", buyer_tin="000000999")], today=TODAY)
        self.assertEqual(codes(r), ["buyer_mismatch"])
        r = review([request("100.00", borrower_tin="000000301"), invoice("a", "1", buyer_tin="000000301")], today=TODAY)
        self.assertEqual(result_of(r, "Buyer on invoices"), PASSED)

    def test_used_in_another_project(self):
        old = [{"where": "DEMO-118, request 4", "supplier": "Намуна Бетон МЧЖ", "tin": "000000101", "number": "nb 214", "amount": 600_000_000, "date": "2026-09-02"}]
        r = with_project(earlier_invoices=old)
        self.assertEqual(codes(r), ["repeated_invoice"])
        self.assertIn("DEMO-118", r["findings"][0]["message"])


class Packets(unittest.TestCase):
    def test_clean_packet_passes_everything(self):
        r = review(DOCS["full_clean"], CLEAN, today=TODAY)
        self.assertEqual(r["findings"], [])
        self.assertEqual({c["result"] for c in r["checks"]}, {PASSED})

    def test_issue_packet(self):
        project = json.loads((ROOT / "examples/full_issues/project.json").read_text(encoding="utf-8"))
        r = review(DOCS["full_issues"], project, today=TODAY)
        self.assertEqual(sorted(codes(r)), sorted(["repeated_invoice", "possible_repeat", "project_not_active", "ahead_of_progress", "line_overdrawn", "funds_short"]))
        self.assertEqual(result_of(r, "Invoices against the request"), QUESTION)

    def test_no_project_file_means_not_checked(self):
        r = review(DOCS["full_clean"], today=TODAY)
        self.assertEqual(r["findings"], [])
        for check in r["checks"]:
            if check["group"] in ("Project status", "Budget and payments"):
                self.assertEqual(check["result"], NOT_CHECKED, check)


SELLER, BUYER = ("“NAMUNA BETON” MCHJ", "000000101"), ("“NAMUNA QURILISH” MCHJ", "000000302")
ITEMS = [("Beton M350", "00000000000000001", "m3", 400, 480_000_000), ("Yetkazib berish xizmati", "00000000000000002", "xizmat", 1, 120_000_000)]


@unittest.skipUnless(Path("/System/Library/Fonts/Supplemental/Arial.ttf").exists(), "The forms are drawn with macOS Arial")
class OfficialForm(unittest.TestCase):
    """Invented invoices drawn in the layout of the official form. They are not real invoices."""

    def read(self, number="NB-214", seller=SELLER, buyer=BUYER, items=ITEMS, pages=1, **options):
        import pymupdf
        from official_form import draw
        with tempfile.TemporaryDirectory() as folder:
            path, pdf = Path(folder) / "invoice.pdf", pymupdf.open()
            for i in range(pages):
                draw(pdf, number if not i else f"{number}-{i}", (8, 12, 2026), seller, buyer, items, **options)
            pdf.save(path)
            return extract(path)

    def test_layouts(self):
        cyrillic = dict(seller=("«НАМУНА БЕТОН» МЧЖ", "000000101"), buyer=("«НАМУНА ҚУРИЛИШ» МЧЖ", "000000302"))
        long_name = ("“NAMUNA BETON VA TEMIR-BETON BUYUMLARI ISHLAB CHIQARISH ZAVODI” mas’uliyati cheklangan jamiyati", "000000101")
        for options in ({}, dict(lang="cyr", **cyrillic), dict(lang="ru", **cyrillic), dict(title_first=True), dict(stacked=True), dict(vat=False),
                        dict(decimals=0), dict(pad=1, decimals=0), dict(seller=long_name)):
            with self.subTest(options=options):
                d = self.read(**options)
                f = d["fields"]
                self.assertEqual((d["kind"], d["form"]), ("invoice", "official"))
                self.assertEqual((f["invoice_id"], f["date"], f["contract"], f["contract_date"]), ("NB-214", "2026-12-08", "14", "2026-09-01"))
                self.assertEqual((f["seller_tin"], f["buyer_tin"], f["amount"], f["currency"]), ("000000101", "000000302", "600000000.00", "UZS"))
                self.assertFalse([k for k in f if k.endswith("_ambiguous")])
                self.assertEqual(name_key(f["buyer"]), name_key("Namuna Qurilish MCHJ"))

    def test_table_over_two_pages(self):
        d = self.read(items=[(f"Armatura {i}", "00000000000000003", "tonna", 3, 20_000_000) for i in range(1, 31)])
        self.assertEqual((len(d["pages"]), d["fields"]["amount"], d["references"]["amount"]["page"]), (2, "600000000.00", 2))

    def test_unproved_total_is_marked(self):
        self.assertTrue(self.read(total=601_000_000)["fields"]["amount_ambiguous"])
        self.assertTrue(self.read(extra=("SHNQ normativ shifri 4.01-06",))["fields"]["amount_ambiguous"])

    def test_digits_that_may_be_split_are_not_used(self):
        # 857 + 142 = 999 looks like a correct sum if "107 142 857" is cut into three numbers.
        from einvoice import Word, amounts
        row = [Word(x, 0, x + 15, 10, text, 1) for x, text in ((0, "119"), (22, "999"), (44, "999"))]
        self.assertFalse(amounts(row)[1])

    def test_missing_and_invalid_tax_id(self):
        self.assertNotIn("seller_tin", self.read(seller=(SELLER[0], "________"))["fields"])
        self.assertTrue(self.read(seller=(SELLER[0], "00000010"))["fields"]["seller_tin_invalid"])

    def test_two_invoices_in_one_file(self):
        f = self.read(pages=2)["fields"]
        self.assertTrue(f["invoice_id_ambiguous"] and f["amount_ambiguous"])

    def test_review(self):
        asked = request("1200000000.00", borrower_tin="000000301", contractor_tin="000000302")
        r = review([asked, self.read(), self.read()], today=TODAY)
        self.assertEqual(codes(r), ["repeated_invoice"])
        r = review([request("600000000.00", contractor_tin="000000999"), self.read()], today=TODAY)
        self.assertEqual(codes(r), ["buyer_mismatch"])
        r = review([request("600000000.00"), self.read(total=601_000_000)], today=TODAY)
        self.assertEqual(result_of(r, "Invoices against the request"), NOT_CHECKED)


class Uzbek(unittest.TestCase):
    def test_every_text_has_a_pair(self):
        needed = set()
        for file in ("engine.py", "project_checks.py", "contractor.py", "materials.py", "expert_review.py", "evidence.py", "app.py"):
            for node in ast.walk(ast.parse((ROOT / file).read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("T", "_", "safe") and node.args and isinstance(node.args[0], ast.Constant):
                    needed.add(node.args[0].value)
        # Labels that reach the translation through a variable: finding titles, columns, dates and choices.
        app = (ROOT / "app.py").read_text(encoding="utf-8")
        titles = next(n.value for n in ast.walk(ast.parse(app)) if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "TITLES")
        needed |= set(ast.literal_eval(titles).values()) | set(re.findall(r"(?:pick|day|amount)\(\w,'([^']+)'", app)) | set(re.findall(r"(?:text|money_column)\('([^']+)'\)", app))
        needed |= set(evidence.WATCHED) | {materials.EXCHANGE, "Photo, not read as text", "First saved version", "Version that was sent"}
        measured = json.loads((ROOT / "benchmark/december_2026.json").read_text(encoding="utf-8"))["tests"]
        needed |= {text for row in measured for text in row.values()}
        needed |= {"Yes", "No", contractor.REGISTERS, contractor.GROUP, *contractor.NAMES}
        self.assertEqual({x for x in needed if x not in UZ}, set())
        for english, uzbek in UZ.items():
            extra = set(re.findall(r"{(\w+)}", uzbek)) - set(re.findall(r"{(\w+)}", english))
            self.assertFalse(extra, english)

    def test_findings_and_checks(self):
        project = json.loads((ROOT / "examples/full_issues/project.json").read_text(encoding="utf-8"))
        r, second = review(DOCS["full_issues"], project, today=TODAY), review(DOCS["full_files"], FILES, today=TODAY)
        for text in [f["message"] for x in (r, second) for f in x["findings"]] + [c[k] for x in (r, second) for c in x["checks"] for k in ("group", "check", "result", "detail")]:
            self.assertIn(getattr(text, "template", text), {**UZ, "30.10.2027.": ""})
            self.assertEqual(translate(text, "en"), str(text))

    def test_names_from_documents_are_not_translated(self):
        self.assertEqual(translate(T("Buyer STIR missing: {files}.", files="Date"), "uz"), "Xaridorning STIRi yo'q: Date.")
        self.assertEqual(copy.deepcopy(T("Both total {total}.", total="{x}")), "Both total {x}.")


class ProjectFile(unittest.TestCase):
    def test_each_problem_alone(self):
        cases = {
            "project_not_active": dict(record={"status": "Frozen"}),
            "contractor_mismatch": dict(record={"contractor_tin": "000000999", "contractor": "Boshqa MCHJ"}),
            "deadline_passed": dict(record={"deadline": "2026-12-01"}, start_date="2027-01-01"),
            "line_overdrawn": dict(row=(1, {"budget": 3_400_000_000})),
            "ahead_of_progress": dict(row=(1, {"inspected": 60})),
            "funds_short": dict(cost_to_finish=4_400_000_000),
            "behind_schedule": dict(start_date="2023-01-15"),
        }
        for code, change in cases.items():
            with self.subTest(code):
                self.assertEqual(codes(with_project(**change)), [code])

    def test_overspent_line_needs_a_question_in_both_checks(self):
        r = with_project(row=(1, {"budget": 3_400_000_000}))
        self.assertEqual(result_of(r, "Budget lines"), QUESTION)
        self.assertEqual(result_of(r, "Paid against inspected progress"), QUESTION)

    def test_totals(self):
        self.assertIn("rows_total_mismatch", codes(with_project(row=(1, {"request": 900_000_000}))))
        self.assertIn("earlier_total_changed", codes(with_project(row=(0, {"paid": 1_900_000_000}))))

    def test_limits_are_not_crossed_at_the_edge(self):
        # Paid share is 70%. With a gap of 5 points, 65% inspected is still allowed.
        self.assertEqual(codes(with_project(row=(1, {"inspected": 65}))), [])
        self.assertEqual(codes(with_project(row=(1, {"inspected": 64}))), ["ahead_of_progress"])
        self.assertEqual(codes(with_project(cost_to_finish=4_300_000_000)), [])

    def test_blank_is_not_zero(self):
        for blank in (None, "", float("nan"), "abc"):
            r = with_project(row=(1, {"paid": blank}))
            self.assertEqual(codes(r), [], blank)
            for check in ("Budget lines", "Paid against inspected progress", "Earlier payments"):
                self.assertEqual(result_of(r, check), NOT_CHECKED, (check, blank))
        self.assertEqual(result_of(with_project(own_funds_left=None), "Money left to finish"), NOT_CHECKED)
        self.assertEqual(result_of(with_project(row=(1, {"inspected": None})), "Schedule"), NOT_CHECKED)

    def test_old_or_undated_record_is_not_a_pass(self):
        for day in (None, "2026-10-01", "2027-01-05"):
            self.assertEqual(result_of(with_project(record={"checked_on": day}), "Site status"), NOT_CHECKED, day)

    def test_other_project_or_currency_is_not_compared(self):
        r = with_project(project_id="DEMO-999")
        self.assertEqual(codes(r), ["project_file_mismatch"])
        self.assertEqual(result_of(r, "Budget lines"), NOT_CHECKED)
        self.assertEqual(result_of(with_project(currency="USD"), "Budget lines"), NOT_CHECKED)

    def test_saved_file_is_validated(self):
        self.assertEqual(clean_project(CLEAN)["budget"], CLEAN["budget"])
        for bad in ([], {}, {"budget": "x"}, {"budget": [1]}, {"record": "x"}, {"other": 1}):
            with self.assertRaises(ValueError, msg=str(bad)):
                clean_project(bad)


def rating_rows(letters, last=(2026, 12, 12)):
    """One row for each month, the newest last."""
    year, month, day = last
    return [{"date": date(year - (month - 1 - i < 0), (month - 1 - i) % 12 + 1, day).isoformat(), "rating": x, "score": None} for i, x in reversed(list(enumerate(reversed(letters))))]


class Contractor(unittest.TestCase):
    def test_only_the_rating_differs(self):
        for name in ("01_request.pdf", "02_invoice_beton.pdf", "03_invoice_metall.pdf", "04_work_report.pdf"):
            self.assertEqual((ROOT / "examples/full_clean" / name).read_bytes(), (ROOT / "examples/full_contractor" / name).read_bytes())
        self.assertEqual([k for k in CLEAN if CLEAN[k] != FELL[k]], ["ratings"])
        r = review(DOCS["full_clean"], FELL, today=TODAY)
        self.assertEqual(codes(r), ["rating_below_minimum"])
        self.assertEqual(str(r["findings"][0]["message"]), "The contractor's state rating is DDD (12.12.2026). The bank's minimum is C. It last met the minimum on 11.11.2026, with C. Ask about this before paying.")
        self.assertEqual([result_of(r, x) for x in contractor.NAMES], [PASSED, QUESTION, QUESTION, PASSED])

    def test_minimum(self):
        for now, minimum, expected in [("C", "C", PASSED), ("CC", "C", PASSED), ("AAA", "A", PASSED), ("DDD", "C", QUESTION), ("DD", "DDD", QUESTION), ("D", "D", PASSED), ("C", None, NOT_CHECKED), ("C", "Z", NOT_CHECKED)]:
            with self.subTest((now, minimum)):
                r = with_project(ratings=rating_rows([now] * 12), min_rating=minimum)
                self.assertEqual(result_of(r, "State rating"), expected)
                self.assertEqual(codes(r), ["rating_below_minimum"] if expected == QUESTION else [])

    def test_twelve_months(self):
        fell = with_project(ratings=rating_rows(["BB", "BB", "B"]), min_rating="C")
        self.assertEqual(codes(fell), ["rating_fell"])
        self.assertEqual(result_of(fell, "State rating"), PASSED)
        # It dropped once and came back. That is shown, but it is not a question.
        back = with_project(ratings=rating_rows(["DDD", "DDD", "DD", "DDD"]), min_rating="DDD")
        self.assertEqual(codes(back), [])
        self.assertIn("below the bank's minimum on 12.11.2026", next(c["detail"] for c in back["checks"] if c["check"] == "Rating over 12 months"))
        self.assertEqual(codes(with_project(ratings=rating_rows(["D", "DD", "DDD", "C"]), min_rating="C")), [])
        self.assertEqual(result_of(with_project(ratings=rating_rows(["C"])), "Rating over 12 months"), NOT_CHECKED)
        shuffled = rating_rows(["BB", "BB", "B"])[::-1]
        self.assertEqual(codes(with_project(ratings=shuffled, min_rating="C")), ["rating_fell"])

    def test_old_missing_or_foreign_lookup_is_not_a_pass(self):
        cases = {"other company": {"tin": "000000999"}, "no STIR": {"tin": None}, "no date": {"viewed_on": None}, "too old": {"viewed_on": "2026-12-17"}, "future": {"viewed_on": "2026-12-26"}}
        for name, change in cases.items():
            with self.subTest(name):
                r = with_project(registers=change)
                self.assertEqual([result_of(r, x) for x in contractor.NAMES], [NOT_CHECKED] * 4)
                self.assertEqual(codes(r), [])
        self.assertEqual(result_of(with_project(registers={"viewed_on": "2026-12-18"}), "State rating"), PASSED)
        for part in ("registers", "ratings"):
            project = {k: v for k, v in CLEAN.items() if k != part}
            self.assertNotIn(PASSED if part == "registers" else QUESTION, [result_of(review(DOCS["full_clean"], project, today=TODAY), x) for x in contractor.NAMES[1:3]])

    def test_unclear_rating_is_not_a_pass(self):
        for rows in (rating_rows(["C", "C?"]), [{"date": None, "rating": "C", "score": 21}], rating_rows(["C", "C"], (2026, 9, 11)), rating_rows(["C"], (2027, 1, 9))):
            r = with_project(ratings=rows)
            self.assertEqual((codes(r), result_of(r, "State rating")), ([], NOT_CHECKED), rows)
        self.assertEqual(result_of(with_project(registers={"category": "Loyiha"}), "State rating"), NOT_CHECKED)

    def test_no_rating(self):
        r = with_project(registers={"rated": "No"}, ratings=[])
        self.assertEqual(codes(r), ["contractor_not_rated"])
        self.assertEqual(codes(with_project(registers={"rated": "No"}, ratings=[], min_rating=None)), [])
        # The register did not answer. This is not the same as "No".
        silent = with_project(registers={"rated": None}, ratings=[])
        self.assertEqual((codes(silent), result_of(silent, "State rating")), ([], NOT_CHECKED))

    def test_bad_faith(self):
        for end, expected in [("2028-11-19", QUESTION), (None, QUESTION), ("2026-12-25", QUESTION), ("2026-12-24", PASSED)]:
            r = with_project(registers={"bad_faith": "Yes", "bad_faith_to": end})
            self.assertEqual(result_of(r, "Bad-faith register"), expected, end)
            self.assertEqual(codes(r), ["contractor_bad_faith"] if expected == QUESTION else [])
        self.assertEqual(result_of(with_project(registers={"bad_faith": None}), "Bad-faith register"), NOT_CHECKED)

    def test_name(self):
        self.assertEqual(codes(with_project(registers={"name": "«НАМУНА ҚУРИЛИШ» МЧЖ"})), [])
        self.assertEqual(codes(with_project(registers={"name": "Boshqa Savdo MCHJ"})), ["tax_id_name_mismatch"])
        self.assertEqual(result_of(with_project(registers={"name": None}), "Name in the registers"), NOT_CHECKED)

    def test_lookup(self):
        """The public site is replaced by fixed answers, so this test needs no internet."""
        point = lambda day, rating: {"date": day, "reyting": rating, "sumbal": 21.04}
        roads, building = {"type": 1, "category": "Avtomobil yo'llari", "points": [point("2026-12-12", "A")]}, {"type": 0, "category": "Umumqurilish", "points": [point("2026-11-11", "C"), point("2026-12-12", "DDD")]}
        entry = {"inn": 123456789, "name": "X MCHJ", "begin_date": "2026-11-20", "end_date": "2028-11-19"}

        def site(history, listed, name="“X” MCHJ"):
            def ask(path, **params):
                self.assertIn("123456789", json.dumps(params))
                answer = listed if path.startswith("tender") else history if "graph" in params["url"] else {"firma": {"name": name}}
                if isinstance(answer, Exception):
                    raise answer
                return answer
            return contractor.look_up("123456789", today=TODAY, ask=ask)

        found, unread = site([roads, building], [entry, {**entry, "inn": 999999999, "end_date": "2030-01-01"}])
        self.assertEqual(([x["rating"] for x in found["ratings"]], unread), (["C", "DDD"], []))
        self.assertEqual(found["registers"], {"tin": "123456789", "name": "“X” MCHJ", "viewed_on": "2026-12-25", "category": "Umumqurilish", "rated": "Yes", "bad_faith": "Yes", "bad_faith_from": "2026-11-20", "bad_faith_to": "2028-11-19"})
        self.assertEqual(clean_project(found)["registers"], found["registers"])
        found, _ = site([roads], [])
        self.assertEqual((found["registers"]["category"], found["registers"]["bad_faith"]), ("Avtomobil yo'llari", "No"))
        found, _ = site([], [])
        self.assertEqual((found["registers"]["rated"], found["ratings"]), ("No", []))
        found, unread = site(OSError("offline"), OSError("offline"))
        self.assertEqual((found["registers"]["rated"], found["registers"]["bad_faith"], len(unread)), (None, None, 2))
        found, unread = site([{"type": 0, "changed": 1}], [{"changed": 1}])
        self.assertEqual((found["registers"]["rated"], found["registers"]["bad_faith"], found["ratings"], len(unread)), (None, None, [], 2))
        never = lambda *a, **k: self.fail("a number was sent")
        for tin in ("", "000000302", "12345678901234", "12345678", "abc"):
            with self.assertRaises(ValueError):
                contractor.look_up(tin, ask=never)


class Materials(unittest.TestCase):
    DEALS = tuple((materials.classify(name), unit, Decimal(price), Decimal(10), 2, date(2026, 12, 24)) for name, unit, price in [
        ("Арматура д16мм А400", "t", 9_000_000), ("Арматура 10 ст 35 ГС", "t", 11_000_000), ("Портландцемент 42,5 Н (навал)", "t", 600_000), ("Уголок 200х200", "t", 21_000_000)])

    def test_names(self):
        for name, kind in [("Armatura A500C, 16 mm", ("rebar", "16")), ("Арматура 10 ст 35 ГС мерной длины", ("rebar", "10")), ("Периодический профиль 20-35ГС мерной длины", ("rebar", "20")),
                           ("Арматура д18мм длина12000мм ст3сп технические требования А500С", ("rebar", "18")), ("Beton M350", ("concrete", "350")), ("Портландцемент II/А-И 42,5 Н (в мешках)", ("cement", "42.5", "bag")),
                           ("Portlandsement 32,5 (qadoqlanmagan)", ("cement", "32.5", "bulk")), ("Уголок 75х75х6 ст3сп", ("angle", "75")), ("Швеллер 16П ст3пс", ("channel", "16")), ("Портландцемент белый 500", ("special cement",)),
                           ("Yetkazib berish xizmati", None), ("Медная катанка КМО д8мм", None), ("Смеси асфальтобетонные горячие", None), ("G‘isht M100", None), ("Temir-beton plita", None), ("Стеклопластиковая арматура 10 мм", None)]:
            self.assertEqual(materials.classify(name), kind, name)

    def test_price_list_of_the_exchange(self):
        table = materials.deals()
        self.assertGreater(sum(r[4] for r in table), 50)
        self.assertFalse([r for r in table if r[0] is None or r[2] <= 0 or r[3] <= 0])
        kind, found = materials.find_reference(("rebar", "16"), "t", table)
        self.assertEqual(kind[0], "rebar")  # The list changes every week, so only a sensible range is tested.
        self.assertGreaterEqual(found.deals, 2)
        self.assertTrue(4_000_000 < found.low <= found.average <= found.high < 25_000_000)

    def test_reference_needs_two_deals(self):
        one = tuple(r[:4] + (1,) + r[5:] for r in self.DEALS)
        self.assertIsNone(materials.find_reference(("angle", "200"), "t", one))
        self.assertEqual(materials.find_reference(("rebar", "12"), "t", self.DEALS)[0], ("rebar",))  # Other sizes of rebar are close in price.
        self.assertIsNone(materials.find_reference(("angle", "50"), "t", self.DEALS))  # Other sizes of steel angle are not.
        self.assertIsNone(materials.find_reference(("cement", "32.5"), "t", self.DEALS))
        self.assertIsNone(materials.find_reference(("rebar", "16"), "m", self.DEALS))

    def price(self, value, table=None, today=TODAY, **change):
        documents = copy.deepcopy(DOCS["full_clean"])
        line = next(d for d in documents if d["fields"].get("invoice_id") == "NM-58")["items"][0]
        line.update({"price": str(value), **change})
        project, report = copy.deepcopy(CLEAN), __import__("project_checks").Report()
        project["materials"][1]["price"] = None
        materials.check_materials(report, project, [d for d in documents if d["fields"].get("invoice_id") != "NB-214"], today, __import__("project_checks").LIMITS, table or self.DEALS)
        return [f["code"] for f in report.findings], next(c["result"] for c in report.checks if c["check"] == "Prices")

    def test_price_limit(self):
        # The average for 16 mm is 9 million. A quarter more is 11.25 million.
        self.assertEqual(self.price(11_250_000), ([], PASSED))
        self.assertEqual(self.price(11_250_001), (["price_above_exchange"], QUESTION))
        self.assertEqual(self.price("11250.01", unit="kg", quantity="40000"), (["price_above_exchange"], QUESTION))
        self.assertEqual(self.price(20_000_000, today=date(2027, 3, 1)), ([], NOT_CHECKED))  # The price list is too old.
        self.assertEqual(self.price(20_000_000, unit="dona"), ([], NOT_CHECKED))
        self.assertEqual(self.price(20_000_000, state="unread"), ([], NOT_CHECKED))

    def test_a_price_below_the_highest_deal_is_not_a_question(self):
        wide = self.DEALS + ((("rebar", "16"), "t", Decimal(15_000_000), Decimal("0.1"), 1, date(2026, 12, 24)),)
        self.assertEqual(self.price(14_000_000, wide), ([], PASSED))

    def test_estimate(self):
        self.assertEqual(codes(with_estimate({"price": 400_000})), ["price_above_estimate"])
        self.assertEqual(result_of(with_estimate({"price": None}), "Prices"), NOT_CHECKED)  # Concrete has one exchange deal only.
        self.assertEqual(codes(with_estimate({"used_before": 2800})), [])  # 2800 + 800 = 3600, exactly the estimate.
        self.assertEqual(codes(with_estimate({"used_before": 2801})), ["quantity_above_estimate"])
        self.assertEqual(codes(with_estimate({"unit": "kg", "needed": 154_999, "used_before": 115_000, "price": 9000}, row=1)), ["quantity_above_estimate"])
        for blank in (None, "", "abc"):
            self.assertEqual(result_of(with_estimate({"used_before": blank}), "Quantity against the estimate"), NOT_CHECKED)
        self.assertEqual(result_of(with_project(materials=[]), "Quantity against the estimate"), NOT_CHECKED)
        self.assertEqual(result_of(with_project(materials=CLEAN["materials"][:1]), "Quantity against the estimate"), NOT_CHECKED)

    def test_the_same_invoice_is_one_delivery(self):
        project = json.loads((ROOT / "examples/full_issues/project.json").read_text(encoding="utf-8"))
        project["materials"][0]["used_before"] = 2800  # The Cyrillic copy of the invoice must not be added.
        self.assertNotIn("quantity_above_estimate", codes(review(DOCS["full_issues"], project, today=TODAY)))

    def test_lines_of_the_form(self):
        import official_form
        a, b = ("“A” MCHJ", "000000101"), ("“B” MCHJ", "000000302")
        items = [("Armatura A500C diametr 16 mm, uzunligi 12 metr, mahalliy ishlab chiqarilgan", "02523001001000000", "tonna", 12.5, 125_000_000), ("Xizmat", "04911001001000000", "xizmat", 1, 7_000_000), ("Sement M500", "02523001001000000", "kg", 1250, 1_000_000)]
        for options in ({}, {"lang": "ru"}, {"lang": "cyr"}, {"vat": False}, {"pad": 1, "decimals": 0}):
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "a.pdf"
                official_form.save(path, "7", (8, 12, 2026), a, b, items, **options)
                lines = extract(path)["items"]
            if options.get("decimals") == 0:  # Rounded prices cannot always be proved. They must never be "wrong" by a rounding.
                self.assertNotIn("proved wrong", [x["state"] for x in lines])
                continue
            self.assertEqual([(x["state"], Decimal(x["quantity"])) for x in lines], [("proved", Decimal("12.5")), ("proved", 1), ("proved", 1250)], options)
            self.assertIn("mahalliy ishlab chiqarilgan", lines[0]["name"])

    def test_wrong_product(self):
        r = with_doc("invoice", items=[{"state": "wrong"}])
        self.assertEqual((codes(r), result_of(r, "Item lines")), (["line_arithmetic"], QUESTION))
        r = with_doc("invoice", items=[{"state": "unread"}])
        self.assertEqual((codes(r), result_of(r, "Item lines")), ([], NOT_CHECKED))

    def test_a_line_that_was_not_counted_is_not_a_pass(self):
        for state in ("wrong", "unread"):
            r = with_doc("invoice", items=[{"state": state}])
            self.assertEqual([result_of(r, x) for x in ("Prices", "Quantity against the estimate")], [NOT_CHECKED] * 2, state)
        documents = copy.deepcopy(DOCS["full_clean"])
        next(d for d in documents if d["kind"] == "invoice")["items"] = []  # One of the two invoices gave no lines.
        r = review(documents, CLEAN, today=TODAY)
        self.assertEqual([result_of(r, x) for x in ("Item lines", "Prices", "Quantity against the estimate")], [NOT_CHECKED] * 3)


class ExpertReview(unittest.TestCase):
    HEAD = "Yig’ma ekspert xulosasi № 123456\nHolati: Ijobiy\nSana:09-11-2023\nObyekt nomi «Maktab»\nBuyurtmachi Namuna Invest MCHJ\nBosh loyihachi X\n1. Umumiy\n"

    def cost(self, text):
        fields = expert_review.read(self.HEAD + text)
        return fields.get("approved_cost"), not fields.get("approved_cost_ambiguous")

    def test_header(self):
        fields = expert_review.read(self.HEAD)
        self.assertEqual([fields[k] for k in ("review_id", "date", "review_result", "review_object", "review_client")], ["123456", "2023-11-09", "Positive", "Maktab", "Namuna Invest MCHJ"])
        self.assertNotIn("approved_cost", fields)
        self.assertIsNone(expert_review.read("Hisob-faktura raqami: 214"))

    def test_cost_needs_a_proof(self):
        self.assertEqual(self.cost("QQS bilan 1 100,500 ming so‘m smeta qiymati 100,500 ming so’mga kamaytirilib, 1 000,000 ming so'm qilib belgilandi"), ("1000000.00", True))
        self.assertEqual(self.cost("qiymati 1 100,500 ming so‘m, 100,500 ming so’mga kamaytirilib, 1 010,000 ming so'm")[1], False)  # The review's own sums do not agree.
        self.assertEqual(self.cost("QQS bilan qiymati 1 120,000 ming so‘m. Shu jumladan QQS 120,000 ming so‘m"), ("1120000.00", True))
        self.assertEqual(self.cost("QQS bilan qiymati 1 120,000 ming so‘m")[1], False)
        self.assertEqual(self.cost("QQSsiz qiymati 1 100,500 ming so‘m, 100,500 ming so’mga kamaytirilib, QQSsiz 1 000,000 ming so'm")[1], False)

    def test_dot_before_the_decimals(self):
        # Reading 71 111 464.270 as one long number is 1,000 times too much, and the sums still agree.
        text = "71 111 464.270 ming so‘m miqdorida topshirilgan qiymati 7 718 688.405 ming so‘mga kamaytirilib, 63 392 775.865 ming so‘m"
        self.assertEqual(self.cost(text), ("63392775865.00", True))
        self.assertEqual(self.cost(text.replace(".", ",")), ("63392775865.00", True))
        self.assertEqual(self.cost("1.100.500,5 ming so‘m qiymati 500,5 ming so‘mga kamaytirilib, 1.100.000 ming so‘m"), ("1100000000.00", True))

    def test_russian(self):
        self.assertEqual(self.cost("стоимость объекта в сумме 369 712,789 тыс.сум с НДС снижена на 10 914,042 тыс.сум и составила 358 798,747 тыс.сум"), ("358798747.00", True))

    def test_checks(self):
        change = lambda **f: with_doc("expert_review", fields=f)
        self.assertEqual(codes(change(review_result="Negative")), ["review_negative"])
        self.assertEqual(result_of(change(review_result=None), "Review result"), NOT_CHECKED)
        self.assertEqual(codes(change(date="2024-12-24", review_years="2")), ["review_expired"])
        self.assertEqual(codes(change(date="2024-12-25", review_years="2")), [])
        self.assertEqual(codes(change(review_client="Boshqa Kompaniya MCHJ")), ["review_other_client"])
        self.assertEqual(result_of(change(review_client="Намуна Инвест МЧЖ"), "Review is for this borrower"), PASSED)
        self.assertEqual(codes(change(approved_cost="10499999999.00")), ["budget_above_review"])
        self.assertEqual(result_of(change(approved_cost_ambiguous=True), "Approved cost against the bank’s budget"), NOT_CHECKED)
        self.assertEqual(result_of(with_project(currency="USD"), "Approved cost against the bank’s budget"), NOT_CHECKED)
        none = review([d for d in DOCS["full_clean"] if d["kind"] != "expert_review"], CLEAN, today=TODAY)
        self.assertEqual([result_of(none, x) for x in ("Review result", "Review is for this borrower")], [NOT_CHECKED] * 2)


class Files(unittest.TestCase):
    def test_packet(self):
        r = review(DOCS["full_files"], FILES, today=TODAY)
        self.assertEqual(sorted(codes(r)), sorted(["file_changed", "price_above_exchange", "quantity_above_estimate", "budget_above_review", "photo_repeated"]))
        self.assertEqual(result_of(r, "Invoices against the request"), PASSED)
        self.assertEqual(next(d for d in DOCS["full_files"] if d["changes"])["changes"], {"amount": ("260000000.00", "400000000.00")})

    def test_a_stamp_or_a_signature_is_not_a_change(self):
        import pymupdf as fitz
        source = ROOT / "examples/full_clean/02_invoice_beton.pdf"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "stamped.pdf"
            path.write_bytes(source.read_bytes())
            with fitz.open(path) as pdf:
                pdf[0].insert_text((500, 570), "Imzolandi 09.12.2026 12:30")
                pdf.saveIncr()
            self.assertEqual(len(evidence.earlier_versions(path.read_bytes())), 1)
            self.assertEqual(extract(path)["changes"], {})
        self.assertEqual(evidence.earlier_versions(source.read_bytes()), [])

    def test_pictures_for_the_officer(self):
        import pymupdf as fitz
        data = (ROOT / "examples/full_files/03_invoice_metall.pdf").read_bytes()
        with fitz.open(stream=evidence.earlier_versions(data)[0], filetype="pdf") as old, fitz.open(stream=data, filetype="pdf") as sent:
            self.assertEqual(len(evidence.version_pictures(old, sent)), 2)
            self.assertIsNone(evidence.version_pictures(sent, sent))
        photo = next(d for d in DOCS["full_files"] if d["kind"] == "photo")["photo"]
        self.assertEqual(evidence.earlier_picture(photo, FILES)[1], "DEMO-118, request 4")
        photo = next(d for d in DOCS["full_clean"] if d["kind"] == "photo")["photo"]
        self.assertIsNone(evidence.earlier_picture(photo, CLEAN))
        self.assertIsNone(evidence.earlier_picture(photo, {}))

    def test_an_edit_that_breaks_the_total_is_still_found(self):
        import pymupdf as fitz
        import official_form
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.pdf"
            official_form.save(path, "7", (8, 12, 2026), ("“A” MCHJ", "000000101"), ("“B” MCHJ", "000000302"), [("Beton M350", "06810100001000000", "m³", 10, 112_000_000)])
            with fitz.open(path) as pdf:
                places = pdf[0].search_for("112 000 000.00")
                for place in places:
                    pdf[0].add_redact_annot(place + (0, 1, 0, -1))
                pdf[0].apply_redactions(graphics=0)
                for place in places:  # Only the total is raised. Quantity, price and VAT stay as they were.
                    pdf[0].insert_text((place.x0, place.y1 - 2), "912 000 000.00", fontname="helv", fontsize=7)
                pdf.saveIncr()
            d = extract(path)
        self.assertTrue(d["fields"].get("amount_ambiguous") or "amount" not in d["fields"])
        self.assertEqual(d["changes"], {"numbers": ("112", "912")})
        r = review([request("100.00"), d], today=TODAY)
        self.assertIn("file_changed", codes(r))
        for lang, words in (("uz", "hujjatdagi sonlar: 112 → 912"), ("ru", "числа в документе: 112 → 912")):
            self.assertIn(words, letter.draft(r, r["findings"], lang))

    def test_photos(self):
        from PIL import Image, ImageEnhance
        first, second = (Image.open(ROOT / "examples/photos" / n) for n in ("concrete_frame.jpg", "frame_with_crane.jpg"))
        mark = evidence.fingerprint(first)
        w, h = first.size
        edited = ImageEnhance.Brightness(first.crop((w // 8, h // 8, w, h))).enhance(1.25).resize((300, 380))
        self.assertGreater(evidence.likeness(mark, evidence.fingerprint(edited)), evidence.SAME_PHOTO)
        self.assertLess(evidence.likeness(mark, evidence.fingerprint(second)), 0.6)
        self.assertEqual(evidence.likeness(mark, "broken"), 0.0)

    def test_date_and_place(self):
        where = lambda **p: with_doc("photo", photo=p)
        self.assertEqual(codes(where(taken="2026-11-06")), [])  # 45 days before the request of 21 December.
        self.assertEqual(codes(where(taken="2026-11-05")), ["photo_old"])
        self.assertEqual(codes(where(latitude=41.3089)), [])
        self.assertEqual(codes(where(latitude=41.3095)), ["photo_far"])
        self.assertEqual(result_of(where(taken="2027-05-01"), "Photo date and place"), NOT_CHECKED)
        self.assertEqual(result_of(with_project(site_latitude=None), "Photo date and place"), NOT_CHECKED)
        self.assertEqual(result_of(with_project(earlier_photos=[]), "Repeated photos"), NOT_CHECKED)

    def test_an_unreadable_scan_is_not_a_photo(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "blank.png"
            Image.new("RGB", (800, 1100), "white").save(path)
            with Image.open(path) as image:
                self.assertGreater(evidence.paper_share(image), 0.9)

    def test_next_request_remembers_this_one(self):
        after = next_project(DOCS["full_clean"], CLEAN, TODAY)
        json.dumps(after)
        self.assertEqual(clean_project(after)["materials"][0]["used_before"], 2600)
        r = review(DOCS["full_clean"], after, today=TODAY)
        self.assertEqual(sum(c == "repeated_invoice" for c in codes(r)), 2)
        self.assertIn("photo_repeated", codes(r))
        self.assertEqual(after["budget"][1]["paid"], 3_500_000_000)
        self.assertEqual(CLEAN["budget"][1]["paid"], 2_500_000_000)


class ServerScans(unittest.TestCase):
    """The reader of the public site. Tesseract itself is replaced, so this runs everywhere."""

    def page(self, table):
        from PIL import Image, ImageDraw
        image = Image.new("L", (1650, 1100), 255)
        draw = ImageDraw.Draw(image)
        for i in range(9):
            draw.text((90, 160 + i * 90), "Armatura 16 mm 250 000 000.00", fill=0)
            if table:
                draw.line((60, 130 + i * 90, 1590, 130 + i * 90), fill=0, width=3)
                draw.line((60 + i * 190, 130, 60 + i * 190, 850), fill=0, width=3)
        draw.rectangle((0, 0, 1650, 60), fill=0)
        return image

    def test_only_tables_are_cleaned(self):
        import numpy as np
        import scan_reader
        self.assertTrue(scan_reader.has_table(self.page(True)))
        self.assertFalse(scan_reader.has_table(self.page(False)))
        clean = np.asarray(scan_reader.without_lines(self.page(True)))
        self.assertGreater(clean[131, 700], 200)  # The line is gone.
        self.assertLess(clean[30, 700], 60)  # The dark banner is still there.
        self.assertTrue((clean[160:175, 90:200] < 128).any())  # The letters are still there.

    def test_a_page_without_a_table_is_read_as_it_is(self):
        import scan_reader
        real, seen = (scan_reader.tesseract, scan_reader.installed), []
        scan_reader.tesseract, scan_reader.installed = lambda: "tesseract", lambda binary, wanted=scan_reader.LANGUAGES: "+".join(wanted)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                for table in (False, True):
                    path = Path(tmp) / f"{table}.png"
                    self.page(table).save(path)
                    scan_reader.read(path, ask=lambda binary, image, languages, mode: seen.append((image.size, languages, mode)) or "")
        finally:
            scan_reader.tesseract, scan_reader.installed = real
        self.assertEqual(seen[0], ((1650, 1100), "eng+rus+uzb", 6))
        self.assertGreater(seen[1][0][0], 3000)
        self.assertEqual(seen[1][1:], ("uzb+uzb_cyrl+rus+eng", 4))

    def test_number_is_read_twice(self):
        import scan_reader
        real, scan_reader.tesseract = scan_reader.tesseract, lambda: "tesseract"
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "a.png"
                self.page(True).save(path)
                lines = [{"words": [{"text": "МВ-862-сон", "bbox": [300, 300, 420, 330]}]}]
                answer = lambda *texts: (lambda left: lambda *a, **k: left.pop(0))(list(texts))
                self.assertEqual(scan_reader.second_reading(path, lines, "МВ-862", answer("aaru NB-862-coH", "NB-862")), "NB-862")
                self.assertEqual(scan_reader.second_reading(path, lines, "МВ-862", answer("MB-862")), "МВ-862")
                self.assertIsNone(scan_reader.second_reading(path, lines, "МВ-862", answer("NB-862", "HB-862")))
                self.assertIsNone(scan_reader.second_reading(path, lines, "МВ-862", answer("NB-882", "NB-882")))
        finally:
            scan_reader.tesseract = real

    def test_joined_digits_need_a_proof(self):
        word = lambda x, text, w: einvoice.Word(x, 0, x + w, 10, text, 1, (1, 0))
        row = [word(0, "1214", 20), word(23, "137", 15), word(41, "500.00", 28)]
        self.assertEqual(einvoice.amounts(row)[0], [Decimal("1214137500.00")])
        embedded = [w._replace(part=None) for w in row]
        self.assertNotEqual(einvoice.amounts(embedded)[0], [Decimal("1214137500.00")])


class Letter(unittest.TestCase):
    def test_every_code_has_both_languages(self):
        import re
        source = "".join((ROOT / f).read_text(encoding="utf-8") for f in ("engine.py", "project_checks.py", "contractor.py", "materials.py", "expert_review.py", "evidence.py"))
        used = set(re.findall(r'(?:add|report\.find)\(\s*"([a-z_]+)"', source)) | {"price_above_exchange", "price_above_estimate", "repeated_invoice", "possible_repeat", "tax_id_conflict"}
        self.assertGreaterEqual(len(used), 20)
        for lang in ("uz", "ru"):
            self.assertEqual(used - letter.INTERNAL, set(letter.QUESTIONS[lang]))

    def test_every_finding_fills_its_template(self):
        results = [
            review(DOCS["full_issues"], json.loads((ROOT / "examples/full_issues/project.json").read_text(encoding="utf-8")), today=TODAY),
            with_project(record={"contractor_tin": "000000999", "deadline": "2026-12-01"}, currency="UZS"),
            with_project(row=(0, {"paid": 1_900_000_000, "request": 5}), start_date="2025-01-15"),
            review([request("100.00", borrower_tin="000000301"), invoice("a", "1", seller_tin="000000101", buyer_tin="000000999"), invoice("b", "1", seller_tin="000000102"), invoice("c", "2", amount="-5.00", seller_tin="000000101", supplier="Sahro Savdo")], today=TODAY),
            review([doc("r", "request", project_id="Q", requested_amount="5.00", currency="USD"), invoice("a", "1", borrower_tin="1", borrower_tin_invalid=True)], today=TODAY),
            review([request("100.00")], today=TODAY),
            review(DOCS["full_clean"], FELL, today=TODAY),
            with_project(min_rating="DDD", ratings=FELL["ratings"]),
            with_project(registers={"rated": "No", "bad_faith": "Yes", "bad_faith_to": "2028-11-19"}, ratings=[]),
            review(DOCS["full_files"], FILES, today=TODAY),
            with_doc("photo", photo={"taken": "2026-08-01", "latitude": 41.35, "longitude": 69.24}),
            with_doc("expert_review", fields={"review_result": "Negative", "review_client": "Boshqa Kompaniya MCHJ"}),
            with_doc("expert_review", fields={"date": "2023-12-12", "review_years": "2"}),
            with_doc("invoice", items=[{"state": "wrong"}]),
            with_estimate({"price": 400_000}),
        ]
        seen = set()
        for r in results:
            for lang in ("uz", "ru"):
                text = letter.draft(r, letter.for_borrower(r["findings"]), lang)
                self.assertNotIn("{", text)
                self.assertNotIn("None", text)
            seen |= set(codes(r))
        self.assertEqual(set(letter.QUESTIONS["uz"]) - seen, set())

    def test_another_clients_project_is_not_named(self):
        old = {"supplier": "Намуна Бетон МЧЖ", "tin": "000000101", "number": "nb 214", "amount": 600_000_000, "date": "2026-09-02"}
        for where, named in [("DEMO-118, request 4", False), ("DEMO-2051, request 1", False), ("DEMO-205-B, request 1", False), ("DEMO-205, request 2", True)]:
            r = with_project(earlier_invoices=[{**old, "where": where}])
            self.assertIn(where, r["findings"][0]["message"])  # The officer sees it on the screen.
            for lang in letter.TEXT:
                self.assertEqual(where in letter.draft(r, r["findings"], lang), named, (where, lang))
        r = review(DOCS["full_files"], FILES, today=TODAY)
        for lang in letter.TEXT:
            self.assertNotIn("DEMO-118", letter.draft(r, r["findings"], lang))

    def test_sample_mark(self):
        r = review(DOCS["full_clean"], CLEAN, today=TODAY)
        self.assertTrue(letter.draft(r, [], "uz", sample=True).startswith("NAMUNA"))
        self.assertFalse(letter.draft(r, [], "uz").startswith("NAMUNA"))


if __name__ == "__main__":
    unittest.main()
