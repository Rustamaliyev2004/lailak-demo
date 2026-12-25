# Lailak reviewer demo
A public construction-finance evidence review demonstration.
## Deploy on Streamlit Community Cloud
1. Put this folder's CONTENTS at the root of a new public GitHub repository.
2. In share.streamlit.io choose Create app / deploy from GitHub.
3. Select the repository, branch main, and app.py. Use Python 3.12.
4. Deploy. packages.txt installs the server scan reader and English/Russian/Uzbek models.
5. Open the public URL signed out and run both synthetic packets before submitting the link.
No paid API key is required. Baidu's optional public demo is quota-limited and currently disabled.
## Reviewer workflow
Try the clean and repeated-support example packets. Inspect source pages and download the report.
Upload only public or redacted documents. The current parser supports the explicit labels in engine.py.
## Test provenance
Mac Apple Vision: 69/72 regression fields and 36/36 fresh synthetic challenge fields.
Baidu official demo: 18/18 fields across three generated language samples.
The HOSTED scan reader is Tesseract and these scores must not be attributed to it.
Embedded-text PDFs are read directly using PyMuPDF.
Corrected satellite results are public examples without independent stage labels.
The app does not verify authenticity, approve funding, predict defaults or establish real-bank accuracy.

## Full review: tax ID, project status, budget and question letter (25 December 2026)
- `identity.py` compares companies by STIR first. Names are used only when a STIR is missing. It reads Cyrillic and Latin spellings, ignores legal forms and flags near repeats.
- `project_checks.py` compares the request with the bank's own project file: site status, contractor, deadline, budget lines, earlier payments, money left and schedule. The limits (5 points, 15 points, 30 days) are starting values for the demo, not bank policy.
- `letter.py` drafts questions to the borrower in Uzbek and Russian. The officer edits the draft. The app sends nothing.
- Project status is typed in by the officer. The app does not collect it from the ministry's site.
- The packets `examples/full_issues` and `examples/full_clean` are invented. Tax IDs start with 000000. Rebuild them with `python3 examples/make_full_packets.py`.
- Tests: `python3 -m unittest tests/test_checks.py` and `python3 tests/test_app.py`.

## Official invoice form and Uzbek screen (26 December 2026)
- `einvoice.py` reads the official form (hisobvaraq-faktura, annex 1 to the [invoice regulation](https://lex.uz/uz/docs/-4948595)) by position: number, date, contract, both companies, STIRs, VAT and total. Uzbek Latin, Uzbek Cyrillic and Russian.
- A total is used only when the numbers on the form confirm it. Otherwise it is marked as unclear, and the totals are reported as "Could not check".
- Annex 3 (state-funded building work) and files with two invoices are recognised, but their totals are left for a person.
- Tested on invented invoices drawn in the official layout by `examples/official_form.py`. **Not tested on a real invoice from an e-invoice operator.** Scans of the form were tested with Apple Vision only, not with Tesseract, which the hosted site uses.
- `uzbek.py` holds every Uzbek text next to its English text. Uzbek is the default. Add `?lang=en` to the address to open the English screen.
