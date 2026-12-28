# FilingStory

A single-page, Python-powered visual explorer for MCA-style corporate filing JSON. The sample file contains fictional records for Tarangini Packaging Private Limited, deliberately including duplicates, missing years, revisions and suspicious figures.

## Run locally (offline)

1. Extract the ZIP and open the `FilingStory` folder in VS Code.
2. Start a **static file server** using Python 3:

   ```bash
   python -m http.server 8000
   ```

   On some systems use `python3 -m http.server 8000` or `py -m http.server 8000`.

3. Open **http://localhost:8000** in Chrome, Edge or Firefox.

Do not double-click `index.html`: browser security rules prevent a file:// page from loading the Web Worker, Python modules and WebAssembly runtime. The static file server only serves the bundled files. It never receives uploaded JSON or runs the analysis. There is **no application backend**, account, network API or installation step.

The analysis is done using real Python 3 (Pyodide 0.27.7 / WebAssembly) in a dedicated browser worker. The runtime is bundled, so there is no CDN dependency. When deployed over HTTPS, a service worker caches the app plus sample and runtime for offline revisits after the first successful cache installation. The initial deployed page must be loaded once. Uploaded personal data is never saved in that cache.

## Deploy

- **GitHub Pages:** push the contents of this directory at the repository root. Under repository Settings → Pages, choose Deploy from a branch and the root folder of your chosen branch. Relative URLs also work on a project subpath.
- **Vercel / Netlify:** create a static project (no framework); use this directory as the publish/output directory. No build command or environment variables are required.
- Any HTTPS static host is suitable. Keep all the files in their original relative locations; serve the `.wasm` file with `application/wasm` where possible.

## Explore

- The bundled `assets/filings.json` loads at startup.
- **Load JSON** accepts a file or pasted text. Reset returns to the byte-for-byte original sample; Clear data returns to the empty state.
- The dashboard shows the latest usable FY, INR amounts, profit margin, and YoY growth; clicking a chart year exposes the values and relevant source IDs. Chart units are interchangeable between lakhs and crores. The chart spans all valid years with a navigable window on smaller screens.
- Timeline filter and pagination separate corporate events by filing date. Exact duplicates are omitted from the event count but remain in the issue report and original-record viewers.
- Data-quality findings are filterable and paginated. Source chips open the original object with its zero-based path. Company source opens original top-level metadata.

## Structure

```
FilingStory/
├── index.html            Semantic single-page layout
├── styles.css           Responsive UI
├── app.js               UI, chart, file loader and source viewer
├── worker.js            Browser worker and local Pyodide bridge
├── validation.py        JSON schema and value normalization
├── story.py             Cross-record rules, annual selection, calculations
├── sw.js                Offline static-asset cache
├── assets/filings.json  Original sample
├── vendor/              Bundled Python runtime
└── tests/test_story.py  Standard-library unit tests
```

## Data integrity policies

- Required: a nonempty company name (`company` string, or object with `name`) and an array `filings`. Optional company metadata includes `cin`, `status`, `registered_office` (or `address`), and `note`.
- Supported form names are the eight types in the sample. Unknown forms remain traceable in the timeline without invented meanings. Dates support strict ISO YYYY-MM-DD and Indian DD/MM/YYYY; invalid/unknown and future dates are retained separately and excluded from historical calculations.
- Account units: explicit rupees, lakhs, crores (with known singular equivalents and INR aliases). Numeric strings with valid separators are cleaned. Unsupported units, malformed numbers and non-finite values are not guessed. The maximum absolute monetary amount is bounded to the JavaScript safe-integer limit in rupees to avoid misleading chart precision.
- Duplicate objects are detected after date normalization. Different records sharing the same ID are preserved but excluded from historical calculations. A later statement explicitly marked **Revised** supersedes older accounts; unresolved conflicts produce gaps.
- Missing values and financial years are not filled with zero. Annual return coverage gaps indicate incomplete supplied data, never proof of non-compliance.
- YoY compares only adjacent financial years. Only positive denominators and nonnegative current values generate ordinary percentage growth; otherwise show the absolute difference when available.
- Configurable anomaly heuristic (in `story.py`): drops of at least 80% and increases of at least 500% in revenue/profit are flagged. These are review signals, not factual errors or corrections. The sample's FY 2023-24 revenue remains ₹8.91 lakh.
- Negative profit means loss; negative revenue is flagged. Directors compared using names only when DIN is unavailable. Loan chronology compares lender and amount as possible matches, not verified loan identity. No current loan/charge balance or MCA status is inferred.
- Analysis date comes from the browser's local calendar. The fictional dataset note is preserved.
- Limits: up to 10 MB and 50,000 records per import; timeline and findings are paginated, financial chart windows adapt to screen size. The runtime downloads roughly 13–14 MB of bundled assets on a cold deployed visit.

## Test

```bash
python -m unittest discover -s tests -v
```

All core tests run under regular Python as well as being usable from the local browser runtime. See `THIRD_PARTY_NOTICES.md` for runtime source/licenses.

## Responsible use

FilingStory explains an input extract, not authoritative MCA documents or verified legal/accounting status. It marks incomplete histories and evidence references rather than making compliance assertions or guessing missing data. Always check the original official filings for actual business decisions.

### Optional browser smoke test

With Python Playwright and a Chromium installation available:

```bash
pip install playwright
playwright install chromium
python tests/browser_smoke.py
```

This test starts a temporary local static server and verifies the complete Python/WASM flow, actual upload, empty and malformed inputs, chart controls, source viewers, long inputs, filters, mobile width and offline cache reload. It is not required to run the app.
