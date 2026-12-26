# Lailak reviewer demo
A public construction-finance evidence review demonstration.
## Deploy on Streamlit Community Cloud
1. Put this folder's CONTENTS at the root of a new public GitHub repository.
2. In share.streamlit.io choose Create app / deploy from GitHub.
3. Select the repository, branch main, and app.py. Use Python 3.12.
4. Deploy. packages.txt installs the server scan reader and English/Russian/Uzbek (Latin and Cyrillic) models.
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
- The packets `examples/full_issues`, `examples/full_clean` and `examples/full_contractor` are invented. Tax IDs start with 000000. Rebuild them with `python3 examples/make_full_packets.py`.
- Tests: `python3 -m unittest tests/test_checks.py` and `python3 tests/test_app.py`.

## Official invoice form and Uzbek screen (26 December 2026)
- `einvoice.py` reads the official form (hisobvaraq-faktura, annex 1 to the [invoice regulation](https://lex.uz/uz/docs/-4948595)) by position: number, date, contract, both companies, STIRs, VAT and total. Uzbek Latin, Uzbek Cyrillic and Russian.
- A total is used only when the numbers on the form confirm it. Otherwise it is marked as unclear, and the totals are reported as "Could not check".
- Annex 3 (state-funded building work) and files with two invoices are recognised, but their totals are left for a person.
- Tested on invented invoices drawn in the official layout by `examples/official_form.py`. **Not tested on a real invoice from an e-invoice operator.** Scans are covered in the last section.
- `uzbek.py` holds every Uzbek text next to its English text. Uzbek is the default. Add `?lang=en` to the address to open the English screen.

## Contractor check in state registers (26 December 2026)
- `contractor.py` checks the contractor's state rating against the bank's own minimum, looks for a fall in the last 12 months, and checks the state register of bad-faith contractors.
- The officer presses a button to look up one 9-digit STIR on the ministry's public site, or types the values in. Nothing is looked up automatically. Invented STIRs (000000...) and 14-digit personal numbers are never sent.
- If a register does not answer, the result is "Could not check", never "No".
- A lookup is accepted for 7 days, and the newest rating may be 45 days old. These are starting values for the demo, not bank policy. The register recalculates ratings about once a month.
- Only the general construction rating is compared with the minimum. Road, water and design ratings are left for a person.
- The site has no published API or terms for this use that we found. The ministry's general site terms allow non-commercial use with a link. **Get written permission before charging a bank.**
- **The lookup button does not work on the hosted site. It works when the app runs on our own computer.** On 26 December 2026 the state site did not answer the hosted server in two tries, while it answered our computer in about a second. The hosted app reports this and asks for the values to be typed in.
- `examples/full_contractor` has the same documents as `full_clean`. Only the invented rating is different.

## Prices, quantities, expert review, changed files and photos (26 December 2026)
- `scan_reader.py` prepares scanned tables for Tesseract, the reader of the hosted site: it straightens the page and removes the ruled lines. An invoice number is read twice. If the readings differ, it is left for a person.
- `materials.py` checks each invoice line (quantity x price), compares prices with the state commodity exchange and the approved estimate, and adds up what was bought so far. A price is a question only when it is 25% above the average **and** above the highest deal.
- `prices/uzex_deals.csv` holds one week of public deals from [www.uzex.uz](https://www.uzex.uz). Update it with `python3 prices/update.py`. After 45 days the app stops using old prices and says so. The exchange does not say whether its prices include VAT.
- `expert_review.py` reads the ministry's expert review: result, client and approved cost. A cost is used only when other sums in the text prove it.
- `evidence.py` finds an older version kept inside a PDF, a site photo that was used before (also cropped or resized), and photos that are old or taken elsewhere. A file that was rewritten completely keeps no trace, and messengers remove the date and place from photos.
- "Project file for the next request" saves this request into the bank's file, so the next one is compared with it.
- The question letter names an earlier request only if it belongs to the same project. Another client's project is shown to the officer only.
- Results are in `benchmark/december_2026.json`. The expert reviews in the test are real public documents. They are not in this repository.
- `examples/full_files` shows all of these checks. The photos are public domain (`examples/photos/SOURCES.md`). Their date and place are invented.
- 25%, 45 days and 1 km are starting values for the demo, not bank policy.
- The exchange asks for a link to www.uzex.uz when its data is used. The ministry's general site terms allow non-commercial use with a link. We found no terms for paid use. **Get written permission from both before charging a bank.**
