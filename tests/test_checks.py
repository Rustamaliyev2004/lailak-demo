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
from engine import extract, parse_text, review
from identity import compare_invoices, invoice_key, name_key, parse_date, tax_id
from project_checks import NOT_CHECKED, PASSED, QUESTION, clean_project
import contractor
import letter
from texts import T, translate
from uzbek import UZ

TODAY = date(2026, 12, 25)
CLEAN = json.loads((ROOT / "examples/full_clean/project.json").read_text(encoding="utf-8"))
DOCS = {name: [extract(p) for p in sorted((ROOT / "examples" / name).glob("*.pdf"))] for name in ("full_clean", "full_issues")}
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
        for file in ("engine.py", "project_checks.py", "contractor.py", "app.py"):
            for node in ast.walk(ast.parse((ROOT / file).read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("T", "_", "safe") and node.args and isinstance(node.args[0], ast.Constant):
                    needed.add(node.args[0].value)
        # Labels that reach the translation through a variable: finding titles, columns, dates and choices.
        app = (ROOT / "app.py").read_text(encoding="utf-8")
        titles = next(n.value for n in ast.walk(ast.parse(app)) if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "TITLES")
        needed |= set(ast.literal_eval(titles).values()) | set(re.findall(r"(?:pick|day|amount)\(\w,'([^']+)'", app)) | set(re.findall(r"(?:text|money_column)\('([^']+)'\)", app))
        needed |= {"Yes", "No", contractor.REGISTERS, contractor.GROUP, *contractor.NAMES}
        self.assertEqual({x for x in needed if x not in UZ}, set())
        for english, uzbek in UZ.items():
            extra = set(re.findall(r"{(\w+)}", uzbek)) - set(re.findall(r"{(\w+)}", english))
            self.assertFalse(extra, english)

    def test_findings_and_checks(self):
        project = json.loads((ROOT / "examples/full_issues/project.json").read_text(encoding="utf-8"))
        r = review(DOCS["full_issues"], project, today=TODAY)
        for text in [f["message"] for f in r["findings"]] + [c[k] for c in r["checks"] for k in ("group", "check", "result", "detail")]:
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


class Letter(unittest.TestCase):
    def test_every_code_has_both_languages(self):
        import re
        source = "".join((ROOT / f).read_text(encoding="utf-8") for f in ("engine.py", "project_checks.py", "contractor.py"))
        used = set(re.findall(r'(?:add|report\.find)\(\s*"([a-z_]+)"', source)) | {"repeated_invoice", "possible_repeat", "tax_id_conflict"}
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
        ]
        seen = set()
        for r in results:
            for lang in ("uz", "ru"):
                text = letter.draft(r, letter.for_borrower(r["findings"]), lang)
                self.assertNotIn("{", text)
                self.assertNotIn("None", text)
            seen |= set(codes(r))
        self.assertEqual(set(letter.QUESTIONS["uz"]) - seen, set())

    def test_sample_mark(self):
        r = review(DOCS["full_clean"], CLEAN, today=TODAY)
        self.assertTrue(letter.draft(r, [], "uz", sample=True).startswith("NAMUNA"))
        self.assertFalse(letter.draft(r, [], "uz").startswith("NAMUNA"))


if __name__ == "__main__":
    unittest.main()
