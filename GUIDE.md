# How to use Facility Discovery

This guide walks through running the tool locally and using it end to end. No
prior Python setup required beyond installing the dependencies once.

## 1. Install

```bash
cd facility-discovery
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

On macOS you also need the Playwright browser once, only if you enable
JavaScript-rendered page fetching:

```bash
.venv/bin/playwright install chromium
```

(Optional — the default HTTP fetch handles most company sites without it.)

## 2. Run the app

```bash
.venv/bin/streamlit run streamlit_app.py
```

The app opens at http://localhost:8501.

## 3. Run a discovery

1. Type the **company name** (e.g. `Acme Manufacturing`) — optional, used for
   the report title.
2. Type the **domain** (e.g. `acme.com`) — required. Do not include `https://`.
3. Press **Discover facilities**.

The engine then:

- Discovers official sources for that domain (homepage, sitemap, career
  pages, linked PDFs, common subdomains).
- Scans up to **N official sources** (slider, default 12) and stops — it does
  not run open-ended research.
- Extracts facilities from each source using the reusable extractors.
- Classifies each as Manufacturing Plant, Warehouse, Distribution Center,
  Fulfillment Center, Office, Retail Store, R&D / Lab, or Unknown.
- Excludes offices, retail stores, and R&D from the official list.
- Assigns a **confidence** (high / medium / low) and a **status** (review /
  excluded / failed) to every row.

A progress bar shows how many sources have been scanned.

## 4. Read the results

Three tabs:

- **Official facilities** — the substantial, reliable list. Each row shows
  the facility name, type, address, city, confidence, the exact **source URL**
  it came from, and the evidence snippet. Filter by type with the multiselect.
- **Excluded** — offices / retail / R&D the system filtered out, so you can see
  what was deliberately left off the official list.
- **Source audit** — every source URL scanned, its status (confirmed / review
  / failed), and any failure reason. Use this to see exactly what was checked.

## 5. Export

Press **Download official facilities (CSV)** to get a spreadsheet with Name,
Type, Address, City, Region, Confidence, Status, Source URL, and Evidence —
ready to hand to the client or load into a database.

## 6. Optional: LLM mode

By default the tool uses a fast, deterministic heuristic so it runs with **no
API keys**. To upgrade classification and evidence extraction to an LLM:

```bash
export LLM_PROVIDER=openai
export OPENAI_API_KEY=sk-...
.venv/bin/streamlit run streamlit_app.py
```

Or set `LLM_PROVIDER` and `OPENAI_API_KEY` under Streamlit Cloud → Settings →
Secrets. When a key is present, the LLM extracts facilities from each source;
when it is absent, the heuristic runs.

## 7. Command-line use (no UI)

The engine is importable for batch or scheduled runs:

```python
from app import run_discovery

result = run_discovery(
    domain="acme.com",
    company="Acme Manufacturing",
    max_sources=12,
    use_parallel=True,
)
for f in result["official"]:
    print(f.name, f.facility_type, f.city, f.source_url)
```

`result` also exposes `excluded`, `sources_scanned`, `sources_failed`, and
`facilities` (all rows).

## 8. Tuning for a new company

The system is company-agnostic — there is no per-company code. To improve
accuracy on a specific client, use that client's real domains as test cases and
adjust the signal lists in `app/extract.py` (`OFFICIAL_SIGNALS`,
`EXCLUDE_SIGNALS`) or the street/address patterns. The same extractors improve
with each company rather than being rewritten per client.
