# Recorded review · December 14, 2026

The Apple Foundation Models API ran on an Apple Silicon Mac using greedy sampling. Each paragraph had its own session. [Inputs](cases.txt) and [responses](raw.jsonl) correspond by line. Lines 1–12 ran as a batch, then line 13 ran separately. No contract data from an employer or client was used.

| Line | Clause | Model days | Decision |
| ---: | --- | ---: | --- |
| 1 | Invoice payment | 45 | Flag payment window |
| 2 | Automatic renewal | 60 | Flag notice window |
| 3 | Governing law | 0 | Other |
| 4 | Invoice payment | 15 | Match, calendar days |
| 5 | Termination | 14 | Match |
| 6 | Mutual extension | 0 | Review, no deadline |
| 7 | Prompt payment | 0 | Review, no deadline |
| 8 | Negated automatic renewal | 0 | Review, model called it an optional extension |
| 9 | Invoice receipt | 30 | Match |
| 10 | Incomplete renewal clause | 0 | Review, missing notice period |
| 11 | Payment and renewal | 30 | Review, model omitted second deadline |
| 12 | Payment | 10 | Match, business days |
| 13 | Extension option | 0 | Review, no deadline in excerpt |

Six numeric proposals passed the checks, including two flags. Six clauses went to manual review and one was classified as other. These are outcomes on a small development set, not an accuracy estimate. Tests replay recorded outputs, so they check the validator independently of model updates.

## Failure observed
With the first prompt, the model invented a 30-day renewal on line 3. The [saved response](baseline.json) has no supporting words in the input. The revised prompt labels the input and explicitly permits abstention. Line 3 then returned Other. The validator separately rejects the original bad response. On line 11, even a genuine quote containing 30 could hide the second deadline. Counting all numeric day spans prevents publishing that partial answer.

## Sources
- Line 9 adapts the invoice language in a [public SEC exhibit](https://www.sec.gov/Archives/edgar/data/1910844/000167025422000540/document_13.pdf#page=4).
- Line 10 is a deliberately truncated [software license exhibit](https://www.sec.gov/Archives/edgar/data/1114084/000095016803002041/dex1017.htm). The omitted text contains a notice period. The extractor should not guess it.
- Line 13 is a fragment of [FAR 52.217-9](https://www.acquisition.gov/far/52.217-9). Only the supplied words are tested.
- Other lines are synthetic fixtures. No full contract was evaluated.

## Browser smoke test
Loaded the three-line sample in the local UI and submitted it to the live model. The UI displayed a 45-day payment flag, a 60-day notice flag and Other for governing law. The export control became available.

## Import checks
A synthetic two-page PDF was sent through the local import and review endpoints. PDFKit read a 45-day invoice term on page 1. Page 2 consisted of a raster image with a 14-day termination notice split across two lines. Vision recognized both lines and the importer joined them before inference. The local model and validator returned a payment flag (45) and a termination match (14). Standalone PNG recognition also returned the 14-day clause. These clean fixtures do not establish accuracy on degraded scans.

## Audit case
A synthetic contract, invoice and two payment rows were imported through the local HTTP endpoints. Four checks matched and three exceptions were raised. The $100,000 contract was billed at $105,000, the service year was 2027 instead of 2026, and the final transfer was 15 days after January 31. The two transfers ($60,000 and $45,000) fully settled the invoice. An independent Foundation Models call identified a 30-calendar-day payment term. The Excel workpaper was reopened to verify six tabs and an internal evidence hyperlink.

In the browser, the billed amount led back to the invoice line and a follow-up was recorded. The test suite includes duplicate references, missing and partial payments, cent-level discrepancies, unsupported date bases, multiple invoices and stale dispositions. All inputs were synthetic.
