"""Contractor check: state rating, its last 12 months, the bad-faith register and the bank's minimum.

look_up() asks the ministry's public site about one company, and only when the officer presses
the button. check_contractor() applies the rules to what was found or typed in.
A register that did not answer is reported as "Could not check", never as "No".
Every message is a T, so the Uzbek screen can find its pair in uzbek.py.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import requests

from identity import names_alike, tax_id
from project_checks import NOT_CHECKED, PASSED, QUESTION, as_date
from texts import T

API = "https://api.shaffofxarid.uz/api/"
RATING_PAGE = "https://shaffofxarid.uz/reyting/ratings"
BAD_FAITH_PAGE = "https://shaffofxarid.uz/tender/reyestr/dishonest-performers"
REGISTERS = "State registers"
RATINGS = ("AAA", "AA", "A", "BBB", "BB", "B", "CCC", "CC", "C", "DDD", "DD", "D")  # best first
BUILDING = "Umumqurilish"  # The register's name for general construction. Roads and water works are rated separately.
GROUP = REGISTERS
NAMES = ("Name in the registers", "State rating", "Rating over 12 months", "Bad-faith register")


def ask(path, **params):
    """One question to the public site. Raises on any answer that is not a clear success."""
    answer = requests.get(API + path, params=params, timeout=(8, 25))
    answer.raise_for_status()
    body = answer.json()
    if body.get("success") is not True or "data" not in body:
        raise ValueError("unexpected answer")
    return body["data"]


def look_up(tin, today=None, ask=ask):
    """Return (what was found, what could not be read) for one company STIR."""
    tin = str(tin or "").strip()
    if not (tin.isdigit() and len(tin) == 9):
        # A 14-digit number belongs to a person. It is never sent anywhere.
        raise ValueError(T("Enter the contractor's 9-digit STIR first."))
    if tin.startswith("000000"):
        raise ValueError(T("STIRs that start with 000000 are invented samples, so they are not looked up."))
    found = {"tin": tin, "name": None, "viewed_on": (today or date.today()).isoformat(), "category": None,
             "rated": None, "bad_faith": None, "bad_faith_from": None, "bad_faith_to": None}
    ratings, unread = [], []
    # Asked together, because the site sometimes needs 10 to 20 seconds for one answer.
    with ThreadPoolExecutor(3) as pool:
        named = pool.submit(ask, "integration", url=f"v2/category/get/{tin}", type=0)
        history = pool.submit(ask, "integration", url="v1/info/graph-info-v2", param=12, inn=tin)
        listed = pool.submit(ask, "tender/dishonest-users", page=1, per_page=50, q=tin)
    try:
        rows = history.result()
        rated = [row for row in rows if row["points"]]
        if rated:
            best = next((row for row in rated if row["type"] == 0), rated[0])
            ratings = [{"date": p["date"][:10], "rating": p["reyting"], "score": round(float(p["sumbal"]), 1)} for p in best["points"]]
            found["category"] = BUILDING if best["type"] == 0 else str(best["category"])
        found["rated"] = "Yes" if rated else "No"
    except Exception:
        ratings, rated = [], []
        unread.append(T("rating"))
    try:
        entries = [row for row in listed.result() if str(row["inn"]) == tin]
        found["bad_faith"] = "Yes" if entries else "No"
        if entries:
            last = max(entries, key=lambda row: str(row.get("end_date") or "9999"))
            found.update(name=last.get("name"), bad_faith_from=last.get("begin_date"), bad_faith_to=last.get("end_date"))
    except Exception:
        found["bad_faith"] = None
        unread.append(T("bad-faith register"))
    if rated:
        try:
            profile = named.result() if best["type"] == 0 else ask("integration", url=f"v2/category/get/{tin}", type=best["type"])
            found["name"] = profile["firma"]["name"]
        except Exception:
            unread.append(T("company name"))
    return {"registers": found, "ratings": ratings}, unread


def grade(rating):
    """0 is the best. A lower rating has a bigger number."""
    return RATINGS.index(rating)


def day_text(day):
    return f"{day:%d.%m.%Y}"


def check_contractor(report, project, request, today, limits):
    seen_data, record = project.get("registers") or {}, project.get("record") or {}
    rows = [row for row in project.get("ratings") or [] if any(v not in (None, "") for v in row.values())]
    minimum = project.get("min_rating") if project.get("min_rating") in RATINGS else None
    tin = tax_id(request.get("contractor_tin")) or tax_id(record.get("contractor_tin"))
    name = str(request.get("contractor") or record.get("contractor") or "").strip()
    looked_up, seen = tax_id(seen_data.get("tin")), as_date(seen_data.get("viewed_on"))
    listed_name = str(seen_data.get("name") or "").strip()
    who = {"contractor": name or listed_name or tin, "tin": tin or ""}

    def source(where):
        return [{"file": REGISTERS, "page": None, "where": where}]

    blocked = None
    if not rows and seen_data.get("rated") not in ("Yes", "No") and seen_data.get("bad_faith") not in ("Yes", "No"):
        blocked = T("The contractor has not been looked up yet.")
    elif not tin:
        blocked = T("The contractor's STIR is missing.")
    elif looked_up != tin:
        blocked = T("The lookup is for STIR {looked_up}, but the contractor has STIR {tin}. Look it up again.", looked_up=looked_up or "-", tin=tin)
    elif not seen:
        blocked = T("Enter the date when the registers were viewed.")
    elif seen > today:
        blocked = T("The viewing date is later than the review date. Correct one of them.")
    elif (today - seen).days > limits["lookup_age_days"]:
        blocked = T("The record is {n} days old. Look it up again.", n=(today - seen).days)
    if blocked:
        for check in NAMES:
            report.check(GROUP, check, NOT_CHECKED, blocked)
        return

    if not listed_name or not name:
        report.check(GROUP, NAMES[0], NOT_CHECKED, T("The name is missing in the registers or in the request."))
    elif names_alike(name, listed_name):
        report.check(GROUP, NAMES[0], PASSED, T("Same company: {name}.", name=listed_name))
    else:
        report.find("tax_id_name_mismatch", T("STIR {tin} appears with two different names: {supplier} and {other}. Check which one is correct.", tin=tin, supplier=name, other=listed_name),
                    source(T("company name")), tin=tin, supplier=name, other=listed_name)
        report.check(GROUP, NAMES[0], QUESTION, T("The registers name another company: {name}.", name=listed_name))

    check_rating(report, rows, seen_data, minimum, seen, today, limits, who, source(T("rating")))

    listed, until = seen_data.get("bad_faith"), as_date(seen_data.get("bad_faith_to"))
    if listed == "No":
        report.check(GROUP, NAMES[3], PASSED, T("Not on the register on {date}.", date=day_text(seen)))
    elif listed != "Yes":
        report.check(GROUP, NAMES[3], NOT_CHECKED, T("No answer from this register."))
    elif until and until < today:
        report.check(GROUP, NAMES[3], PASSED, T("An earlier entry ended on {date}.", date=day_text(until)))
    else:
        report.find("contractor_bad_faith", T("The contractor is on the state register of bad-faith contractors{until}. Decide under the bank's own rules before paying.", until=T(" until {date}", date=day_text(until)) if until else ""),
                    source(T("bad-faith register")), until=day_text(until) if until else "", **who)
        report.check(GROUP, NAMES[3], QUESTION, T("On the register{until}.", until=T(" until {date}", date=day_text(until)) if until else ""))


def check_rating(report, rows, seen_data, minimum, seen, today, limits, who, source):
    def both(status, detail):
        report.check(GROUP, NAMES[1], status, detail)
        report.check(GROUP, NAMES[2], status, detail)

    if not rows:
        if seen_data.get("rated") != "No":
            return both(NOT_CHECKED, T("No rating entered."))
        report.check(GROUP, NAMES[2], NOT_CHECKED, T("No rating was found."))
        if not minimum:
            return report.check(GROUP, NAMES[1], NOT_CHECKED, T("No rating was found. Enter the bank's minimum to check this."))
        report.find("contractor_not_rated", T("The state rating has no company with STIR {tin}. The bank's minimum is {minimum}. Check the number, or ask for proof of the rating.", tin=who["tin"], minimum=minimum),
                    source, minimum=minimum, **who)
        return report.check(GROUP, NAMES[1], QUESTION, T("No rating was found. The bank's minimum is {minimum}.", minimum=minimum))
    bad = [T("row {n}", n=i) for i, row in enumerate(rows, 1) if not as_date(row.get("date")) or row.get("rating") not in RATINGS]
    if bad:
        return both(NOT_CHECKED, T("Missing or invalid values: {lines}.", lines=bad))
    category = str(seen_data.get("category") or BUILDING)
    if category != BUILDING:
        return both(NOT_CHECKED, T("Rated only for other work: {category}. Check if the bank accepts it.", category=category))
    points = sorted((as_date(row["date"]), row["rating"]) for row in rows)
    points = [p for p in points if today - timedelta(days=370) <= p[0] <= today]
    if not points or (seen - points[-1][0]).days > limits["rating_age_days"]:
        newest = max(as_date(row["date"]) for row in rows)
        return both(NOT_CHECKED, T("The newest rating is from {date}. It is too old or too new for this review.", date=day_text(newest)))

    day, now = points[-1]
    met = [p for p in points if minimum and grade(p[1]) <= grade(minimum)]
    below = bool(minimum) and grade(now) > grade(minimum)
    if not minimum:
        report.check(GROUP, NAMES[1], NOT_CHECKED, T("The rating is {rating} ({date}). Enter the bank's minimum to check it.", rating=now, date=day_text(day)))
    elif below:
        before = T(" It last met the minimum on {date}, with {rating}.", date=day_text(met[-1][0]), rating=met[-1][1]) if met else ""
        report.find("rating_below_minimum", T("The contractor's state rating is {rating} ({date}). The bank's minimum is {minimum}.{before} Ask about this before paying.", rating=now, date=day_text(day), minimum=minimum, before=before),
                    source, rating=now, date=day_text(day), minimum=minimum, **who)
        report.check(GROUP, NAMES[1], QUESTION, T("{rating} on {date}. The bank's minimum is {minimum}.", rating=now, date=day_text(day), minimum=minimum))
    else:
        report.check(GROUP, NAMES[1], PASSED, T("{rating} on {date}. The bank's minimum is {minimum}.", rating=now, date=day_text(day), minimum=minimum))

    if len(points) < 2:
        return report.check(GROUP, NAMES[2], NOT_CHECKED, T("Only one month is available."))
    top = min(grade(p[1]) for p in points)
    old_day, old = next(p for p in reversed(points) if grade(p[1]) == top)
    if grade(now) > top:
        # Below the minimum is already one finding. The borrower gets one question, not two.
        if not below:
            report.find("rating_fell", T("The contractor's state rating fell from {old} ({old_date}) to {rating} ({date}).{note}", old=old, old_date=day_text(old_day), rating=now, date=day_text(day), note=T(" It still meets the bank's minimum, {minimum}.", minimum=minimum) if minimum else ""),
                        source, old=old, old_date=day_text(old_day), rating=now, date=day_text(day), **who)
        return report.check(GROUP, NAMES[2], QUESTION, T("Fell from {old} ({old_date}) to {rating} ({date}).", old=old, old_date=day_text(old_day), rating=now, date=day_text(day)))
    dips = [day_text(p[0]) for p in points if minimum and grade(p[1]) > grade(minimum)]
    report.check(GROUP, NAMES[2], PASSED, T("Not lower than before: {rating}.{note}", rating=now, note=T(" It was below the bank's minimum on {dates}.", dates=dips) if dips and not below else ""))
