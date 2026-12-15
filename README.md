# ClauseTrace
**A local audit workspace for contracts, invoices and payment evidence.**

The sample invoice is fully paid. It still exceeds the contract by $5,000, covers the wrong year and settled 15 days late. ClauseTrace shows which records support each finding, lets reviewers document a follow-up and exports a six-sheet Excel workpaper.

[Reconciliation rules](audit.py) · [Example contract](examples/MSA-12.txt) · [Invoice](examples/INV-102.txt) · [Bank CSV](payments.csv) · [Tests](test_audit.py)

## Evidence before automation

A model invented a 30-day automatic renewal for “This agreement is governed by California law.” [That first response](baseline.json) is now a regression case. ClauseTrace keeps a proposed deadline out of the report unless it can locate the quote and match its day count in the source.

[See the recorded review](REPORT.md) · [Inspect the validator](review.py) · [Run the tests](test_review.py)

## Try it
On macOS with Apple Intelligence enabled, the Foundation Models framework, Swift command line tools and Python 3.10+:

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
swiftc -parse-as-library Extract.swift -o extract
swiftc Import.swift -o importer
python3 review.py
```

Open http://127.0.0.1:8765 and press **Load sample**. For manual import, select the example contract, invoice and payment CSV linked above. Press **Reconcile**. Inspect any result and click a quote to select the supporting line. Record a disposition, reviewer and reason. Export before closing or refreshing the tab.

| Workpaper | Contents |
|---|---|
| Summary | Scope, assumptions and counts |
| Exceptions | Differences and missing evidence |
| Checks | All comparisons and current review status |
| Evidence | Field IDs, file, page or CSV row, line and quote |
| Review log | Session history, timestamps and evidence at review |
| Sources | Original text extraction beside current edited text |

The evidence column links to the first referenced row. Reviews annotate the findings. Changing inputs invalidates current dispositions and retains previous entries in the session log. This is a portable snapshot without authentication or tamper protection. It contains the extracted text. Store exports privately.

## Reconciliation assumptions

- One fully billed USD contract, one invoice per file, multiple payments per invoice. Upload payment records individually or via CSV. Up to 150 records per case and 100 payments per CSV, subject to a 4 MB JSON request limit.
- Field extraction uses English labels and one value per line. See the examples for the exact layout. Check OCR and edit the reviewed text before comparing. Only the reviewed text drives reconciliation.
- Invoice IDs link payments. Comparisons ignore case and extra whitespace. Duplicate or missing IDs require review. Amounts use decimal arithmetic. The service period must match exactly, so partial billing or staged services can yield legitimate differences.
- Dates use YYYY-MM-DD. Net terms count calendar days from invoice date. Final payment date determines settlement only when amounts match. Missing evidence, unsupported terms and ambiguous fields need a person. No FX, amendments, credit memos, discounts or holiday adjustments.
- **AI term check** independently reviews up to 24 candidate lines using the local model. It cannot change the ledger calculations. The sample, TXT, DOCX, CSV and Excel workflow runs on Python with openpyxl alone. PDF, images and inference need the Swift binaries.

## Standalone deadline review
Open http://127.0.0.1:8765/clauses and choose **Upload contract** for a PDF, JPEG, PNG, HEIC, DOCX or plain UTF-8 text file (20 MB maximum). Choose a page, correct extraction errors, then click **Review all**. Use one English clause per line, up to 1,800 characters each. The browser processes eight clauses per batch. Export includes page numbers where available, import method, initial text and edits. For a terminal-only text run (up to 24 lines) use `python3 review.py example.txt`. No API key or remote model endpoint is required.

On any platform with Python 3.10+ and the requirements installed, replay the recorded responses without inference:

```sh
python3 -m unittest -v
python3 replay.py
```

## From text to review queue
1. Python submits each line to a fresh Swift **Foundation Models** session. The on-device LLM proposes a topic, a number of days and a verbatim quote.
2. Python checks schema, topic cues, quote membership and numeric evidence. Ambiguous clauses, missing deadlines and failed model calls go to manual review. A second prompt helped on the original false positive, but the validator also blocks the saved bad response independently.
3. The demo highlights automatic renewals and payment windows over 30 days. Those are example review preferences. A match only confirms textual support. It cannot establish that a date is binding or that the model understood who owes what.

## Document import
PDFKit reads the text layer of each unlocked PDF page (maximum 40 pages). Pages with fewer than 24 letters fall back to Vision OCR. Images also use Vision locally. Check the page selector and compare the text with your file before reviewing, especially digit recognition, columns, line wrapping and partial text layers. A page containing both embedded text and scans may skip image content. DOCX import reads main-body paragraphs only, without pagination, headers, or embedded images. Convert complex layouts to PDF first. Blank pages require manual review. Extracted text is the basis of quote checks, so a matching quote does not rule out OCR errors.

## Scope
This prototype handles simple day-based deadlines. It cannot resolve cross-references, compute calendar dates, interpret amendments, or reliably handle spelled-out numbers and complex exceptions. Review the original document, including lines marked Other. Input stays local in this implementation. Exported reports contain source text. Use non-confidential samples and keep exports private.

Built with OpenAI Codex assistance. The recorded outputs come from Apple’s on-device model. The examples use synthetic text and short public excerpts documented in the report.
