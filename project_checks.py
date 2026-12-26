"""Checks that compare a funding request with the bank's own project file.

The project file is typed in or loaded by the officer. Only contractor.py can ask a public
site, and only when the officer presses the button. A blank value means "could not check". It is never treated as zero.
Every message is a T, so the Uzbek screen can find its pair in uzbek.py.
"""
from datetime import date
from decimal import Decimal, InvalidOperation

from identity import name_key, parse_date, tax_id
from texts import T

PASSED, QUESTION, NOT_CHECKED = "Passed", "Needs a question", "Could not check"
PROJECT_FILE = "Bank project file"
STATUSES = {"In progress": "Jarayonda", "Stopped": "To'xtatilgan", "Frozen": "Muzlatilgan"}
# Starting values for the demo. Each bank should set its own.
LIMITS = {"progress_gap": 5, "schedule_gap": 15, "record_age_days": 30, "lookup_age_days": 7, "rating_age_days": 45,
          "price_gap": 25, "price_age_days": 45, "photo_age_days": 45, "photo_distance_m": 1000}


def number(value):
    """Decimal, or None for blank, text and NaN."""
    if value is None or isinstance(value, bool) or str(value).strip() == "":
        return None
    try:
        result = Decimal(str(value).replace(" ", "").replace("\u00a0", ""))
    except InvalidOperation:
        return None
    return result if result.is_finite() else None


def as_date(value):
    return value if isinstance(value, date) else parse_date(value)


def money(value, currency="UZS"):
    value = Decimal(value)
    digits = 0 if value == value.to_integral_value() else 2
    # Non-breaking spaces keep one amount on one line.
    return (f"{value:,.{digits}f}" + (f" {currency}" if currency else "")).replace(",", "\u00a0").replace(" ", "\u00a0")


def percent(value):
    return f"{Decimal(value):.0f}%"


RECORD_FIELDS = ("status", "checked_on", "contractor", "contractor_tin", "deadline")
BUDGET_FIELDS = ("line", "budget", "paid", "request", "inspected")
MATERIAL_FIELDS = ("material", "unit", "needed", "used_before", "price")
PHOTO_FIELDS = ("where", "date", "fingerprint")
EARLIER_FIELDS = ("where", "supplier", "tin", "number", "amount", "currency", "date")
REGISTER_FIELDS = ("tin", "name", "viewed_on", "category", "rated", "bad_faith", "bad_faith_from", "bad_faith_to")
RATING_FIELDS = ("date", "rating", "score")
FILE_FIELDS = ("project_id", "currency", "review_date", "start_date", "loan_left", "own_funds_left", "cost_to_finish", "min_rating", "site_latitude", "site_longitude")


def clean_project(raw):
    """Keep only known fields from a saved project file. Raise ValueError when it is not one."""
    if not isinstance(raw, dict):
        raise ValueError(T("This is not a Lailak project file."))

    def simple(value):
        return value if isinstance(value, (str, int, float)) and not isinstance(value, bool) else None

    def table(name, fields):
        rows = raw.get(name) or []
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ValueError(T("The '{name}' part of the project file is not a list of rows.", name=name))
        return [{k: simple(row.get(k)) for k in fields} for row in rows]

    record, registers = raw.get("record") or {}, raw.get("registers") or {}
    if not isinstance(record, dict) or not isinstance(registers, dict):
        raise ValueError(T("The 'record' or 'registers' part of the project file is not readable."))
    result = {k: simple(raw.get(k)) for k in FILE_FIELDS}
    result["record"] = {k: simple(record.get(k)) for k in RECORD_FIELDS}
    result["registers"] = {k: simple(registers.get(k)) for k in REGISTER_FIELDS}
    result["ratings"] = table("ratings", RATING_FIELDS)
    result["budget"] = table("budget", BUDGET_FIELDS)
    result["earlier_invoices"] = table("earlier_invoices", EARLIER_FIELDS)
    result["materials"] = table("materials", MATERIAL_FIELDS)
    result["earlier_photos"] = table("earlier_photos", PHOTO_FIELDS)
    if not any(any(v.values()) if isinstance(v, dict) else v for v in result.values()):
        raise ValueError(T("No project details were found in this file."))
    return result


class Report:
    """Collects findings (things to ask about) and checks (what was and was not checked)."""

    def __init__(self):
        self.findings, self.checks = [], []

    def check(self, group, name, status, detail):
        self.checks.append({"group": group, "check": name, "result": status, "detail": detail})

    def find(self, code, message, sources, **data):
        self.findings.append({"code": code, "message": message, "sources": sources, "data": data})


def bank_source(where):
    return {"file": PROJECT_FILE, "page": None, "where": where}


def check_status(report, record, request, today, limits):
    group = "Project status"
    record = record or {}
    status = record.get("status")
    source = [bank_source(T("project record"))]
    seen = as_date(record.get("checked_on"))
    seen_text = T("record viewed {date}", date=f"{seen:%d.%m.%Y}") if seen else T("date of viewing not given")

    if status not in STATUSES:
        report.check(group, "Site status", NOT_CHECKED, T("No status entered from the ministry's public map."))
    elif status in ("Stopped", "Frozen"):
        report.find("project_not_active", T("The project record shows this site as {status} ({local}), {seen}. Ask for the reason before paying.", status=status.lower(), local=STATUSES[status], seen=seen_text),
                    source, status=status, checked_on=f"{seen:%d.%m.%Y}" if seen else "")
        report.check(group, "Site status", QUESTION, T("{status} ({local}), {seen}.", status=status, local=STATUSES[status], seen=seen_text))
    elif seen and (today - seen).days > limits["record_age_days"]:
        report.check(group, "Site status", NOT_CHECKED, T("The record is {n} days old. Look it up again.", n=(today - seen).days))
    elif not seen:
        report.check(group, "Site status", NOT_CHECKED, T("Enter the date when the record was viewed."))
    elif seen > today:
        report.check(group, "Site status", NOT_CHECKED, T("The viewing date is later than the review date. Correct one of them."))
    else:
        report.check(group, "Site status", PASSED, T("{status} ({local}), {seen}.", status=status, local=STATUSES[status], seen=seen_text))

    on_record = {"tin": tax_id(record.get("contractor_tin")), "name": str(record.get("contractor") or "").strip()}
    asked = {"tin": tax_id(request.get("contractor_tin")), "name": str(request.get("contractor") or "").strip()}
    if on_record["tin"] and asked["tin"]:
        same, basis = on_record["tin"] == asked["tin"], T("by STIR")
    elif name_key(on_record["name"]) and name_key(asked["name"]):
        same, basis = name_key(on_record["name"]) == name_key(asked["name"]), T("by name only")
    else:
        same, basis = None, ""
    if same is None:
        report.check(group, "Contractor", NOT_CHECKED, T("The contractor is missing in the request or in the project record."))
    elif same:
        report.check(group, "Contractor", PASSED, T("Same contractor in the request and the record, matched {basis}.", basis=basis))
    else:
        report.find("contractor_mismatch", T("The request names {asked}, but the project record names {on_record}.", asked=asked["name"] or asked["tin"], on_record=on_record["name"] or on_record["tin"]),
                    source, asked=asked["name"] or asked["tin"], on_record=on_record["name"] or on_record["tin"])
        report.check(group, "Contractor", QUESTION, T("Different contractor, compared {basis}.", basis=basis))

    deadline = as_date(record.get("deadline"))
    if not deadline:
        report.check(group, "Deadline", NOT_CHECKED, T("No deadline entered."))
    elif deadline < today:
        report.find("deadline_passed", T("The recorded deadline was {date}, and it has passed. Ask for the new deadline.", date=f"{deadline:%d.%m.%Y}"), source, deadline=f"{deadline:%d.%m.%Y}")
        report.check(group, "Deadline", QUESTION, T("Passed on {date}.", date=f"{deadline:%d.%m.%Y}"))
    else:
        report.check(group, "Deadline", PASSED, f"{deadline:%d.%m.%Y}.")


def check_budget(report, project, request, today, limits):
    group = "Budget and payments"
    names = ["Budget lines", "Paid against inspected progress", "Request against budget lines",
             "Earlier payments", "Money left to finish", "Schedule"]
    lines = [row for row in project.get("budget") or [] if str(row.get("line") or "").strip()]
    budget_currency = str(project.get("currency") or "").upper()
    request_currency = str(request.get("currency") or "").upper()
    blocked = None
    if not lines:
        blocked = T("No budget entered.")
    elif budget_currency and request_currency and budget_currency != request_currency:
        blocked = T("The budget is in {budget} and the request is in {request}.", budget=budget_currency, request=request_currency)
    if blocked:
        for name in names:
            report.check(group, name, NOT_CHECKED, blocked)
        return
    currency = budget_currency or request_currency

    rows = [{"line": str(row["line"]).strip(), **{k: number(row.get(k)) for k in ("budget", "paid", "request", "inspected")}} for row in lines]

    # 1. No line may be paid above its budget. 2. No line may be paid ahead of measured work.
    over, ahead, over_blank, ahead_blank = [], [], [], []
    for row in rows:
        budget, paid, asked, inspected = row["budget"], row["paid"], row["request"], row["inspected"]
        if budget is None or budget < 0 or paid is None or asked is None:
            over_blank.append(row["line"])
            ahead_blank.append(row["line"])
            continue
        total = paid + asked
        if total > budget:
            over.append(row["line"])
            report.find("line_overdrawn", T("{line}: earlier payments and this request total {total}. The budget is {budget}, so the line is over by {over}.", line=row["line"], total=money(total, currency), budget=money(budget, currency), over=money(total - budget, currency)),
                        [bank_source(T("budget line {line}", line=row["line"]))], line=row["line"], total=money(total, currency), budget=money(budget, currency), over=money(total - budget, currency))
            continue
        if budget == 0:
            continue
        if inspected is None or not 0 <= inspected <= 100:
            ahead_blank.append(row["line"])
            continue
        share = total / budget * 100
        if share > inspected + limits["progress_gap"]:
            ahead.append(row["line"])
            report.find("ahead_of_progress", T("{line}: this payment would bring the line to {share} of its budget. The last inspection measured {inspected} of the work.", line=row["line"], share=percent(share), inspected=percent(inspected)),
                        [bank_source(T("budget line {line}", line=row["line"]))], line=row["line"], share=percent(share), inspected=percent(inspected))

    def summarise(name, problem_lines, blank_lines, passed_text):
        blank = T(" Not checked: {lines}.", lines=", ".join(blank_lines)) if blank_lines else ""
        if problem_lines:
            report.check(group, name, QUESTION, T("{lines}.{blank}", lines=problem_lines, blank=blank))
        elif blank_lines:
            report.check(group, name, NOT_CHECKED, T("Missing or invalid values: {lines}.", lines=", ".join(blank_lines)))
        else:
            report.check(group, name, PASSED, passed_text)

    summarise(names[0], over, over_blank, T("All {n} lines stay within budget.", n=len(rows)))
    # A line above its budget is ahead of the work too. It already has its own finding.
    summarise(names[1], ahead + [T("{line} (over budget)", line=line) for line in over], ahead_blank, T("No line is more than {n} points ahead of the inspection.", n=limits["progress_gap"]))

    # 3. The amounts entered per line must add up to the request document.
    requested = number(request.get("requested_amount"))
    asked_rows = [row["request"] for row in rows]
    if requested is None or None in asked_rows:
        report.check(group, names[2], NOT_CHECKED, T("The requested amount or a line amount is missing."))
    elif sum(asked_rows) != requested:
        report.find("rows_total_mismatch", T("The budget lines for this request add up to {rows}. The request document says {requested}. Correct the project file, or ask how the amount is split.", rows=money(sum(asked_rows), currency), requested=money(requested, currency)),
                    [bank_source(T("budget table"))], rows=money(sum(asked_rows), currency), requested=money(requested, currency))
        report.check(group, names[2], QUESTION, T("The totals differ."))
    else:
        report.check(group, names[2], PASSED, T("Both total {total}.", total=money(requested, currency)))

    # 4. The borrower's figure for earlier payments must match the bank's.
    stated = number(request.get("paid_before"))
    paid_rows = [row["paid"] for row in rows]
    paid_total = None if None in paid_rows else sum(paid_rows)
    if stated is None or paid_total is None:
        report.check(group, names[3], NOT_CHECKED, T("The request does not state earlier payments, or a bank amount is missing."))
    elif stated != paid_total:
        report.find("earlier_total_changed", T("The request says {stated} was paid earlier. The bank's file says {recorded}. The difference is {gap}.", stated=money(stated, currency), recorded=money(paid_total, currency), gap=money(abs(stated - paid_total), currency)),
                    [bank_source(T("earlier payments"))], stated=money(stated, currency), recorded=money(paid_total, currency), gap=money(abs(stated - paid_total), currency))
        report.check(group, names[3], QUESTION, T("The two totals differ."))
    else:
        report.check(group, names[3], PASSED, T("Both say {total}.", total=money(stated, currency)))

    # 5. Loan and own money left after this payment must cover the remaining work.
    loan_left, own_left, to_finish = (number(project.get(k)) for k in ("loan_left", "own_funds_left", "cost_to_finish"))
    if None in (requested, loan_left, own_left, to_finish):
        report.check(group, names[4], NOT_CHECKED, T("Enter the loan left, the developer's own money left and the estimated cost to finish."))
    else:
        available = loan_left + own_left - requested
        if available < to_finish:
            report.find("funds_short", T("After this payment {available} would be left. The remaining work is estimated at {needed}. The project would be short by {short}.", available=money(available, currency), needed=money(to_finish, currency), short=money(to_finish - available, currency)),
                        [bank_source(T("money left to finish"))], available=money(available, currency), needed=money(to_finish, currency), short=money(to_finish - available, currency))
            report.check(group, names[4], QUESTION, T("Short by {short}.", short=money(to_finish - available, currency)))
        else:
            report.check(group, names[4], PASSED, T("{available} left for work estimated at {needed}.", available=money(available, currency), needed=money(to_finish, currency)))

    # 6. Share of time used against share of work inspected, weighted by budget.
    start, deadline = as_date(project.get("start_date")), as_date((project.get("record") or {}).get("deadline"))
    complete_rows = all(r["budget"] is not None and r["budget"] >= 0 and r["inspected"] is not None and 0 <= r["inspected"] <= 100 for r in rows)
    total_budget = sum(r["budget"] for r in rows) if complete_rows else 0
    if not start or not deadline or deadline <= start or today < start or not total_budget:
        report.check(group, names[5], NOT_CHECKED, T("Start date, deadline or inspected progress is missing."))
    else:
        used = min(Decimal((today - start).days) / Decimal((deadline - start).days) * 100, Decimal(100))
        done = sum(r["budget"] * r["inspected"] for r in rows) / total_budget
        detail = T("{used} of the time used, {done} of the work inspected.", used=percent(used), done=percent(done))
        if used - done > limits["schedule_gap"]:
            report.find("behind_schedule", T("{detail} Ask for an updated schedule.", detail=detail), [bank_source(T("schedule"))], used=percent(used), done=percent(done))
            report.check(group, names[5], QUESTION, detail)
        else:
            report.check(group, names[5], PASSED, detail)
