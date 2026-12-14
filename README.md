# ClauseTrace
**A local contract deadline reviewer with a paper trail.**

A model invented a 30-day automatic renewal for “This agreement is governed by California law.” [That first response](baseline.json) is now a regression case. ClauseTrace keeps a proposed deadline out of the report unless it can locate the quote and match its day count in the source.

[See the recorded review](REPORT.md) · [Inspect the validator](review.py) · [Run the tests](test_review.py)

## Try it
On macOS with Apple Intelligence enabled, the Foundation Models framework, Swift command line tools and Python 3.10+:

```sh
swiftc -parse-as-library Extract.swift -o extract
python3 review.py
```

Open http://127.0.0.1:8765 and try the sample or load a UTF-8 text file. Use one English clause per line, up to 24 clauses, 1,800 characters each. Export the findings as JSON. For a terminal-only run use `python3 review.py example.txt`. No API key, third-party packages or remote model endpoint are required.

On any platform with Python 3.10+, replay the recorded responses without inference:

```sh
python3 -m unittest -v
python3 replay.py
```

## From text to review queue
1. Python submits each line to a fresh Swift **Foundation Models** session. The on-device LLM proposes a topic, a number of days and a verbatim quote.
2. Python checks schema, topic cues, quote membership and numeric evidence. Ambiguous clauses, missing deadlines and failed model calls go to manual review. A second prompt helped on the original false positive, but the validator also blocks the saved bad response independently.
3. The demo highlights automatic renewals and payment windows over 30 days. Those are example review preferences. A match only confirms textual support. It cannot establish that a date is binding or that the model understood who owes what.

## Scope
This prototype handles simple day-based deadlines. It cannot resolve cross-references, compute calendar dates, interpret amendments, or reliably handle spelled-out numbers and complex exceptions. Review the original document, including lines marked Other. Input stays local in this implementation. Exported reports contain source text. Use non-confidential samples and keep exports private.

Built with OpenAI Codex assistance. The recorded outputs come from Apple’s on-device model. The examples use synthetic text and short public excerpts documented in the report.
