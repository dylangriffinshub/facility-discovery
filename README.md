# Facility Discovery — company-agnostic facility extraction engine

Feed it a company domain. It finds manufacturing plants, warehouses,
distribution centers, and fulfillment centers from the company's own web
presence, and keeps the exact source URL and evidence for every row.

**Live demo:** deploy `streamlit_app.py` to Streamlit Cloud (link added on deploy).

See **[GUIDE.md](GUIDE.md)** for step-by-step usage.

## What it does

- **Company-agnostic.** One engine, no per-company scrapers. The same
  reusable extractors run for any domain.
- **Reusable extractors, one per content type:** standard HTML, JavaScript
  rendered pages (Playwright), embedded map data / underlying APIs, PDFs and
  spreadsheets, career portals and job postings.
- **LLM-assisted classification** (OpenAI) with a fast deterministic
  heuristic fallback, so it runs with zero credentials.
- **Exact source URLs preserved.** Every facility carries the URL it came
  from plus the supporting evidence snippet.
- **Exclusions.** Office, retail, and R&D rows are tagged and excluded from
  the official list.
- **Confidence / review / failure statuses** on every row. A source that
  errors is marked failed and explained, not dropped silently.
- **Stops after N official sources** (configurable), not open-ended research.
- **Normalization + duplicate matching.** Two mentions of one plant collapse
  to a single row. CSV export for the client.

## Layout

```
streamlit_app.py        UI: domain input, facility table, filters, CSV export
app/models.py           Facility / Finding / SourceStatus dataclasses
app/crawl.py            Company-agnostic source discovery (subdomains, sitemap, careers, PDFs)
app/extract.py          Per-content-type extractors + classify (LLM or heuristic)
app/engine.py           Orchestrator: fan-out, N-source cap, dedup, grading
```

## Run locally

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run streamlit_app.py
```

Opens on http://localhost:8501. Enter a domain (e.g. `acme.com`) and press
**Discover facilities**.

## Optional: LLM mode

Set `LLM_PROVIDER=openai` and `OPENAI_API_KEY` in the environment (or
Streamlit Cloud Secrets). Classification and evidence extraction then use the
LLM instead of the heuristic fallback.
