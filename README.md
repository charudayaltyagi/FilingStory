# FilingStory

FilingStory is a client-side web application that turns raw MCA-style company filings into a clear, traceable visual story. It helps chartered accountants, lawyers and business owners understand a company's financial performance and corporate history without manually reading every filing.

**Live demo:** [filingstory.vercel.app](https://filingstory.vercel.app/)

**Source:** [GitHub repository](https://github.com/charudayaltyagi/FilingStory)

## Why FilingStory?

Company filings can contain inconsistent dates, different monetary units, duplicate records, revised statements and missing financial periods. Simply plotting raw numbers can lead to misleading conclusions.

FilingStory addresses this problem by validating and normalizing the input before building an interactive dashboard. Every important financial value, event and data-quality finding is linked to its original filing reference.

## Features

- **60-second company overview:** Company name, reported CIN and status, latest financials, profit margin and a short plain-English summary.
- **Interactive financial charts:** Year-wise revenue, profit/loss and year-over-year changes, with consistent INR lakh and crore units.
- **Corporate timeline:** Chronological incorporation, accounts, annual returns, director changes, share allotments and loan events.
- **Data quality report:** Detects anomalies and explains the affected records and how each issue was handled.
- **Dynamic input:** Upload or paste another company's supported JSON extract, clear the dashboard or reset to the original sample.
- **Traceability:** Click filing references to inspect the original JSON records.
- **Privacy:** Processing takes place entirely inside the browser. No account, backend API or AI API key is required.
- **Responsive interface:** Desktop and mobile-friendly charts, filtered and paginated records, and accessible empty/error states.
- **Offline support:** The bundled application can run locally without internet access; on HTTPS hosts, the service worker enables offline revisits after the first successful cache installation.

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Data processing | Python 3 |
| Python runtime | Pyodide 0.27.7 (WebAssembly) |
| Background computation | Web Worker |
| Charts | Browser-native SVG |
| Offline support | Service Worker |
| Deployment | Vercel |

I developed the application using AI-assisted development, with deterministic Python validation rules rather than an LLM for financial calculations. This keeps the results reproducible, explainable and traceable.

## How it works

```mermaid
flowchart TD
    A[JSON file or pasted input] --> B[JavaScript file reader]
    B --> C[Web Worker and Pyodide]
    C --> D[Python parser and schema validation]
    D --> E[Data normalization]
    E --> F[Cross-record anomaly detection]
    F --> G[Financial calculations and story]
    G --> H[Company dashboard]
    G --> I[Financial charts]
    G --> J[Filing timeline]
    F --> K[Data quality report]
```

### Data processing

The application separates data-processing logic from the user interface:

- `validation.py` parses JSON, validates record types, standardizes dates and normalizes explicitly reported currency units.
- `story.py` detects duplicate or conflicting records, identifies explicitly revised accounts, checks chronological inconsistencies, calculates yearly changes and returns a structured view model.
- `worker.js` runs Python in a dedicated browser worker so data processing does not block the interface.
- `app.js` renders the processed results and handles user interaction.

### Data-quality handling

| Issue | How it is handled |
|---|---|
| Duplicate filing | Count once after normalization; preserve original records |
| Same ID with conflicting details | Flag and exclude unresolved records from calculations |
| Mixed rupees, lakhs and crores | Convert explicit units to a consistent INR base |
| Inconsistent dates | Normalize supported formats |
| Missing or invalid date | Keep source visible; exclude from historical calculations |
| Future date or filing before incorporation | Flag; do not treat as a confirmed historical event |
| Missing financial year | Display a chart gap rather than an invented zero |
| Explicitly revised accounts | Use the later revised statement and retain the original |
| Unknown units or malformed numbers | Skip unusable values rather than guessing |
| Suspicious financial changes | Flag reported values without correcting them |
| Director or loan chronology inconsistency | Flag for review; do not infer identities or loan balances |

Negative profit is treated as a valid loss. Ordinary YoY percentage growth is calculated only for adjacent financial years with a positive baseline and nonnegative current value. A change of at least 500% upward or 80% downward is a configurable review heuristic, not proof of an error.

## Sample input

FilingStory expects a JSON object containing a company name and a filings array.

```json
{
  "note": "Fictional demonstration data.",
  "company": "Example Products Private Limited",
  "filings": [
    {
      "id": "E1001",
      "form": "Incorporation",
      "filed": "2022-07-15",
      "financial_year": null,
      "directors": ["Example Director"],
      "capital_inr": 100000
    },
    {
      "id": "E1002",
      "form": "Accounts",
      "filed": "2024-10-28",
      "financial_year": "2023-24",
      "unit": "lakhs",
      "revenue": 238.5,
      "profit": 21.4
    }
  ]
}
```

Optional top-level metadata includes `cin`, `status`, `registered_office` (or `address`) and `note`. The eight supported filing types are Incorporation, Accounts, Annual return, Share allotment, Loan registered, Loan repaid, Director joined and Director left.

The bundled fictional sample contains 19 raw filings for Tarangini Packaging Private Limited. The parser identifies 18 distinct records, eight usable financial years, and 17 grouped data-quality findings. Missing CIN or status values are displayed as **Not reported**.

## Getting started

### Run locally

1. Clone the repository:

   ```bash
   git clone https://github.com/charudayaltyagi/FilingStory.git
   cd FilingStory/FilingStory
   ```

   Alternatively, download the project and open the folder containing `index.html` in VS Code.

2. Start a local static file server using Python 3:

   ```bash
   python -m http.server 8000
   ```

   On Windows, `py -m http.server 8000` is an alternative. On systems using the `python3` command, run `python3 -m http.server 8000`.

3. Visit [http://localhost:8000](http://localhost:8000).

No npm or pip dependencies are required to run the app because the Python runtime is bundled.

> The local server only serves static files. It does not receive uploaded JSON or perform data analysis. Open the app through the local HTTP address rather than double-clicking the HTML file.

### Use the application

1. Explore the default fictional sample.
2. Click **Load JSON** to select a local file or paste JSON.
3. Review the company summary, charts, filing timeline and anomaly report.
4. Click a filing reference to inspect its raw data.
5. Use **Reset to sample** to restore the default dataset.

## Project structure

```text
FilingStory/
├── index.html
├── styles.css
├── app.js
├── worker.js
├── validation.py
├── story.py
├── sw.js
├── assets/
│   ├── filings.json
│   └── favicon.svg
├── vendor/
│   └── Bundled Pyodide runtime
├── tests/
│   ├── test_story.py
│   └── browser_smoke.py
├── TEST_REPORT.md
└── THIRD_PARTY_NOTICES.md
```

## Testing

From the application directory:

```bash
python -m unittest discover -s tests -v
```

The original project passed 13 Python unit tests. Browser integration testing also covered:

- Actual JSON file upload and pasted JSON
- Malformed input, missing sections and empty filings
- Financial chart controls, timeline filtering and source records
- A 2,500-record input with long strings
- A 375 px mobile viewport with no horizontal document overflow
- Offline reload using bundled and cached Python/WebAssembly files

An optional browser smoke test is available in `tests/browser_smoke.py` (requires Playwright and Chromium). See `TEST_REPORT.md` for the detailed verification results.

## Deployment

FilingStory is deployed as a static website on Vercel.

| Vercel setting | Value |
|---|---|
| Application preset | Other |
| Root directory | `FilingStory` (the nested application folder in this repository) |
| Build command | Empty |
| Output directory | `.` |
| Install command | Empty |
| Environment variables | None |

The same static application can be hosted on Netlify or GitHub Pages, provided the directory containing `index.html` and the bundled runtime is served with its original relative file paths.

## Limitations and future scope

- The current parser expects the supported MCA-style JSON schema; arbitrary field names and unrelated JSON structures are not automatically mapped.
- Inputs are limited to 10 MB and 50,000 filing records for browser responsiveness.
- Pyodide adds approximately 14 MB of bundled runtime assets, so the first online load can take longer than later cached visits.
- Anomaly rules identify issues for human review. They do not establish fraud, confirm legal non-compliance or independently verify MCA records.
- Future improvements could include reviewable schema mapping, additional MCA form types and downloadable anomaly reports.

## Credits

The Python browser runtime is powered by [Pyodide](https://pyodide.org/). Third-party licensing and source information are documented in `THIRD_PARTY_NOTICES.md`.

All sample company figures and identities are fictional. FilingStory interprets supplied records and does not replace review of official corporate filings.
