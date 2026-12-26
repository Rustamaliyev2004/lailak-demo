"""Click through the app without a browser. Run: python3 tests/test_app.py"""
from pathlib import Path
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).parent.parent
app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
app.query_params["lang"] = "en"


def ok():
    assert not app.exception, [x.message for x in app.exception]


def box(label):
    return next(x for x in app.selectbox if x.label == label)


def radio(label):
    return next(x for x in app.radio if x.label == label)


def metric(label):
    return next(x.value for x in app.metric if x.label.startswith(label))


def review(packet):
    box("Example packet").select(packet).run()
    app.button(key="run").click().run()
    ok()


app.run()
ok()
review("Full review: request with problems")
assert metric("Items to clarify") == "6", metric("Items to clarify")
draft = app.text_area[0].value
assert draft.startswith("NAMUNA") and "NB-214" in draft and "6. " in draft
radio("Letter language").set_value("Русский").run()
ok()
assert app.text_area[0].value.startswith("ОБРАЗЕЦ")
app.multiselect[0].set_value([0]).run()
ok()
assert "2. " not in app.text_area[0].value.split("1. ")[1]
# Changing the status updates the findings without reading the documents again.
box("Site status on the public map").select("In progress").run()
ok()
assert metric("Items to clarify") == "5"
review("Full review: clean request")
assert metric("Items to clarify") == "0"
assert any("No inconsistency" in x.value for x in app.success)
assert not any(x.label == "Draft letter" for x in app.text_area)
assert any(b.label.startswith("Project file for the next request") for b in app.get("download_button"))
review("Full review: prices, quantities and changed files")
assert metric("Items to clarify") == "5", metric("Items to clarify")
assert "260 000 000" in app.text_area[0].value.replace("\u00a0", " ") and "uzex.uz" in app.text_area[0].value
assert any("Two versions inside this PDF" in str(x.value) for x in [*app.markdown, *app.subheader, *app.caption])
review("Full review: contractor’s rating fell")
assert metric("Items to clarify") == "1" and "DDD" in app.text_area[0].value
app.button(key="full_contractor_lookup").click().run()  # An invented STIR is refused before anything is sent.
ok()
assert any("invented samples" in x.value for x in app.error)
box("Bank’s minimum rating for contractors").select("DDD").run()
ok()
assert metric("Items to clarify") == "1"  # It meets the lower minimum now, but it still fell.
assert any("fell from C" in str(x.value) for x in app.markdown)
for page, needed in [("Evidence & benchmark", "69 / 72"), ("Satellite histories", None), ("Pilot plan", None)]:
    radio("Workspace").set_value(page).run()
    ok()
    assert needed is None or any(needed in str(x.value) for x in app.metric)
radio("Workspace").set_value("Document review").run()
app.segmented_control[0].set_value("Upload documents").run()
ok()

# The Uzbek screen is the default. Switching the language must keep the packet, the edits and the review.
app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
ok()
app.selectbox(key="packet_uz").select("Full review: request with problems").run()
app.button(key="run").click().run()
ok()
assert metric("Savollar") == "6"
app.selectbox(key="full_issues_status_uz").select("In progress").run()
app.multiselect[0].set_value([0, 2]).run()
app.radio(key="section_uz")  # The menu is there in Uzbek.
assert metric("Savollar") == "5"
app.radio(key="lang").set_value("en").run()
ok()
assert app.selectbox(key="full_issues_status_en").value == "In progress" and app.multiselect[0].value == [0, 2]
assert app.selectbox(key="packet_en").value == "Full review: request with problems"
assert metric("Items to clarify") == "5", metric("Items to clarify")
app.radio(key="lang").set_value("uz").run()
ok()
assert metric("Savollar") == "5"
# A lookup fills the form. The public site is replaced by a fixed answer here.
import contractor
real, answer = contractor.look_up, {"registers": {"tin": "000000302", "name": "Namuna Qurilish", "viewed_on": "2026-12-25", "category": "Umumqurilish", "rated": "Yes", "bad_faith": "Yes", "bad_faith_from": "2026-11-20", "bad_faith_to": "2028-11-19"}, "ratings": [{"date": "2026-11-11", "rating": "C", "score": 21.0}, {"date": "2026-12-12", "rating": "C", "score": 21.0}]}
contractor.look_up = lambda tin: (answer, [contractor.T("company name")])
app.button(key="full_issues_lookup").click().run()
contractor.look_up = real
ok()
assert metric("Savollar") == "6", metric("Savollar")
assert any("19.11.2028" in str(x.value) for x in app.markdown) and any("kompaniya nomi" in x.value for x in app.warning)
for page in ("Evidence & benchmark", "Satellite histories", "Pilot plan", "Document review"):
    app.radio(key="section_uz").set_value(page).run()
    ok()
print("App test passed")
