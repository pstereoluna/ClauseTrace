# ClauseTrace
**A local contract deadline reviewer with a paper trail.**

A model invented a 30-day automatic renewal for “This agreement is governed by California law.” [That first response](baseline.json) is now a regression case. ClauseTrace keeps a proposed deadline out of the report unless it can locate the quote and match its day count in the source.

[See the recorded review](REPORT.md) · [Inspect the validator](review.py) · [Run the tests](test_review.py)

## Try it
On macOS with Apple Intelligence enabled, the Foundation Models framework, Swift command line tools and Python 3.10+:

```sh
swiftc -parse-as-library Extract.swift -o extract
swiftc Import.swift -o importer
python3 review.py
```

Open http://127.0.0.1:8765 and choose **Upload contract** for a PDF, JPEG, PNG, HEIC, DOCX or plain UTF-8 text file (20 MB maximum). Choose a page, correct extraction errors, then click **Review all**. Use one English clause per line, up to 1,800 characters each. The browser processes eight clauses per batch. Export includes page numbers where available, import method, initial text and edits. For a terminal-only text run (up to 24 lines) use `python3 review.py example.txt`. No API key, third-party packages or remote model endpoint are required.

On any platform with Python 3.10+, replay the recorded responses without inference:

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
