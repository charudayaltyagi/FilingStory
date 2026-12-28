# FilingStory verification report

## Python core

13 unit tests passed using Python 3.12 and the standard library. Tests cover the actual sample, raw provenance, deduplication, revision selection, mixed units, financial gaps, YoY, invalid and missing fields, future and pre-incorporation dates, malformed JSON, conflicting records, director consistency, and 5,000-record processing.

## Browser integration

Tested locally in headless Chromium 131 via Playwright:
- Real bundled Pyodide/Python runtime booted and analyzed the byte-for-byte sample.
- 19 input records, 18 distinct records, 8 usable financial years, one missing FY within the nine-year span.
- Latest values: ₹11.246 Cr reported revenue, ₹1.023 Cr profit, 9.10% margin.
- 17 grouped findings: 1 critical, 10 warnings, 6 processing notes.
- Chart unit/mode switching, selected year including missing values, financial data table.
- Timeline filter, original record dialog, issue filter and source links including both YoY years.
- Actual local file upload, malformed JSON, missing section, blank JSON and empty array, sample reset.
- 375px viewport verified with no horizontal document overflow.
- 2,500-record input with long company/form strings, 10 records per displayed timeline page; about 1.6 seconds end to end in the test environment.
- Service-worker cache installed, network disabled and page reloaded: sample dashboard worked entirely offline.
- No external HTTPS requests or uncaught browser page errors observed.

The checks above are functional browser tests, not a comprehensive production security/accessibility audit. The app has not been publicly deployed; browser compatibility beyond the tested Chromium build was not independently verified.
