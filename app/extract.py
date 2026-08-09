"""Reusable extraction methods for each content type the job lists:

  * Standard HTML pages
  * JavaScript-rendered pages (optional Playwright)
  * Interactive maps and underlying APIs
  * PDFs and spreadsheets
  * Career portals and job postings

Every method returns a list[Facility] with the exact source URL preserved and a
confidence + status. Classification uses an LLM when a key is present, otherwise
a deterministic heuristic so the demo runs with zero credentials.
"""

from __future__ import annotations

import os
import re
from typing import Optional

from .models import Facility, EXCLUDED_TYPES

# --------------------------------------------------------------------------
# Shared signals
# --------------------------------------------------------------------------

# Strong phrases that mark a real shipping / production facility.
OFFICIAL_SIGNALS = [
    r"manufactur\w*\s+(plant|facility|site|center|factory)",
    r"(production|assembly|fabrication)\s+(plant|facility|line|site)",
    r"distribution\s+center",
    r"fulfillment\s+center",
    r"\bwarehouse\b",
    r"distribution\s+facility",
    r"plant\s+location",
    r"our\s+(plants|facilities|locations|sites)",
]

# Phrases that mark a NON-shipping location we must exclude.
EXCLUDE_SIGNALS = [
    r"\boffice\b",
    r"headquarters",
    r"\bretail\b",
    r"store\s+location",
    r"showroom",
    r"R&D",
    r"research\s+(and\s+development|lab|laboratory)",
    r"research\s+facility",
]

# A facility name often precedes an address: "Plant 7 — 123 Industrial Pkwy".
NAME_PREFIX = re.compile(
    r"(?:Plant|Facility|Site|Center|DC|Warehouse|Distribution Center|Fulfillment Center)\s*"
    r"(?:#?\d+|[A-Z][\w&.\-]+(?:\s+[A-Z][\w&.\-]+){0,3})?"
)

# US-style address: 123 Main St, City, ST 12345 (also catches variants).
# Street type first, then optional comma + City (letters), comma + ST (2 caps),
# zip. Kept tight so it does not bleed across sentence boundaries.
ADDRESS_RE = re.compile(
    r"\b\d{1,6}\s+[A-Za-z0-9][\w\s.#\-]*(?:Street|St|Avenue|Ave|Road|Rd|"
    r"Blvd|Boulevard|Lane|Ln|Drive|Dr|Parkway|Pkwy|Court|Ct|Way|Place|Pl|"
    r"Highway|Hwy)\b[,\s]+[A-Za-z]+(?:\s[A-Za-z]+)?[,\s]+[A-Z]{2}[,\s]+\d{5}(?:-\d{4})?",
    re.IGNORECASE,
)

CITY_STATE_RE = re.compile(
    r"\b([A-Z][a-zA-Z]+(?:\s[A-Z][a-zA-Z]+)?),\s*([A-Z]{2})\s*\d{5}(?:-\d{4})?",
)

# Map markers / data attributes sometimes carry a type label.
TYPE_HINT_RE = re.compile(
    r"(manufacturing plant|production plant|distribution center|"
    r"fulfillment center|warehouse|office|retail store|r&d|research lab)",
    re.IGNORECASE,
)


def _clean(text: str) -> str:
    # collapse whitespace for easier regex
    return re.sub(r"\s+", " ", text or "").strip()


def classify_type(text: str, name: str = "") -> str:
    """Decide facility type from signal phrases. Heuristic, deterministic."""
    blob = _clean(f"{name} {text}").lower()
    # exclude signals win only when no strong official signal present
    has_official = any(re.search(s, blob) for s in OFFICIAL_SIGNALS)
    has_exclude = any(re.search(s, blob) for s in EXCLUDE_SIGNALS)
    if has_exclude and not has_official:
        if re.search(r"\boffice\b|headquarters", blob):
            return "Office"
        if re.search(r"\bretail\b|store\s+location|showroom", blob):
            return "Retail Store"
        if re.search(r"r&d|research", blob):
            return "R&D / Lab"
    if re.search(r"fulfillment\s+center", blob):
        return "Fulfillment Center"
    if re.search(r"distribution\s+center|distribution\s+facility", blob):
        return "Distribution Center"
    if re.search(r"\bwarehouse\b", blob):
        return "Warehouse"
    if re.search(r"manufactur\w*|production|assembly|fabrication|plant", blob):
        return "Manufacturing Plant"
    return "Unknown"


def _confidence_for(has_address: bool, has_type: bool, source_strength: int) -> str:
    score = source_strength
    if has_address:
        score += 2
    if has_type and has_type is not True:  # explicit known type
        score += 1
    if score >= 3:
        return "high"
    if score >= 2:
        return "medium"
    return "low"


# --------------------------------------------------------------------------
# Optional LLM classification (falls back to heuristic)
# --------------------------------------------------------------------------

def llm_classify(text: str, source_url: str) -> Optional[dict]:
    """Use an LLM to extract facilities if a key is configured.

    Returns list of dicts or None when no provider is set / call fails.
    Kept isolated so the rest of the pipeline runs credential-free.
    """
    provider = os.getenv("LLM_PROVIDER", "").strip().lower()
    if not provider:
        return None

    # OpenAI-compatible providers. Groq and OpenRouter both speak the OpenAI
    # chat completions format, so we just swap base_url + key.
    cfg = {
        "openai":     {"key": "OPENAI_API_KEY",     "url": None,
                       "model": os.getenv("LLM_MODEL", "gpt-4o-mini")},
        "groq":       {"key": "GROQ_API_KEY",       "url": "https://api.groq.com/openai/v1",
                       "model": os.getenv("LLM_MODEL", os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"))},
        "openrouter": {"key": "OPENROUTER_API_KEY", "url": "https://openrouter.ai/api/v1",
                       "model": os.getenv("LLM_MODEL", os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.1-8b-instruct:free"))},
    }.get(provider)
    if not cfg or not os.getenv(cfg["key"]):
        return None

    try:
        from openai import OpenAI
        client = OpenAI(api_key=os.getenv(cfg["key"]), base_url=cfg["url"])
        sys_prompt = (
            "You extract official company facilities from text. "
            "Return JSON: list of {name, facility_type, address, city, region, country}. "
            "facility_type in: Manufacturing Plant, Warehouse, Distribution Center, "
            "Fulfillment Center, Office, Retail Store, R&D / Lab, Unknown. "
            "Exclude offices, retail, R&D unless clearly a production/shipping site. "
            "Only output JSON."
        )
        resp = client.chat.completions.create(
            model=cfg["model"],
            messages=[{"role": "system", "content": sys_prompt},
                      {"role": "user", "content": _clean(text)[:12000]}],
            temperature=0,
        )
        import json
        raw = resp.choices[0].message.content or "[]"
        return json.loads(raw)
    except Exception:
        return None


# --------------------------------------------------------------------------
# Per-content-type extractors
# --------------------------------------------------------------------------

def extract_from_html(html: str, source_url: str, label: str = "HTML page") -> list:
    """Standard + JS-rendered HTML (text already rendered)."""
    text = _clean(re.sub(r"<[^>]+>", " ", html))
    return _extract_blocks(text, source_url, "html", label, strength=2)


def extract_from_pdf(text: str, source_url: str) -> list:
    """PDF / spreadsheet text dumped to string."""
    return _extract_blocks(_clean(text), source_url, "pdf", "PDF", strength=3)


def extract_from_career(text: str, source_url: str) -> list:
    """Career portal / job postings. Locations here are real work sites."""
    facs = _extract_blocks(_clean(text), source_url, "career", "Careers", strength=2)
    # Career pages often list "Location: City, ST" without a full address.
    # Only fall back to city-only rows when the page yielded NO address rows,
    # so we don't duplicate an address we already captured.
    if not any(f.address for f in facs):
        for m in CITY_STATE_RE.finditer(_clean(text)):
            city, region = m.group(1), m.group(2)
            sent = _sentence_of(_clean(text), m.start())
            ftype = classify_type(sent)
            facs.append(Facility(
                name=f"{city} ({region})",
                facility_type=ftype,
                city=city, region=region,
                source_url=source_url,
                confidence=_confidence_for(False, ftype != "Unknown", 2),
                status="excluded" if ftype in EXCLUDED_TYPES else "review",
                evidence=sent.strip()[:160],
                extracted_from="career",
            ))
    return facs


def extract_from_map(text: str, source_url: str) -> list:
    """Interactive map / embedded API JSON. Same block extraction."""
    return _extract_blocks(_clean(text), source_url, "map", "Map/API", strength=3)


def _sentence_of(text: str, pos: int) -> str:
    """Return the sentence (delimited by .!?\n) containing pos."""
    start = text.rfind("\n", 0, pos) + 1
    end = text.find("\n", pos)
    if end == -1:
        end = len(text)
    # also split on sentence terminators before/after
    s2 = text.rfind(". ", 0, pos)
    if s2 != -1 and s2 >= start:
        start = s2 + 2
    e2 = text.find(". ", pos)
    if e2 != -1 and (end == len(text) or e2 < end):
        end = e2 + 1
    return text[start:end]


def _extract_blocks(text: str, source_url: str, crawler: str, label: str, strength: int) -> list:
    facilities: list = []
    # Try LLM first if configured.
    llm = llm_classify(text, source_url)
    if llm:
        for row in llm:
            ft = row.get("facility_type", "Unknown")
            has_addr = bool(row.get("address"))
            facilities.append(Facility(
                name=row.get("name", "Unknown facility"),
                facility_type=ft,
                address=row.get("address", ""),
                city=row.get("city", ""),
                region=row.get("region", ""),
                country=row.get("country", ""),
                source_url=source_url,
                confidence=_confidence_for(has_addr, ft != "Unknown", strength),
                status="excluded" if ft in EXCLUDED_TYPES else "review",
                evidence=row.get("address", "") or text[:120],
                extracted_from=crawler,
            ))
        return facilities

    # Heuristic path: classify each address within its OWN sentence only,
    # so a nearby different facility type cannot contaminate the row.
    seen = set()
    for m in ADDRESS_RE.finditer(text):
        addr = m.group(0).strip()
        if addr in seen:
            continue
        seen.add(addr)
        sent = _sentence_of(text, m.start())
        cs = CITY_STATE_RE.search(addr)
        city = cs.group(1) if cs else ""
        region = cs.group(2) if cs else ""
        ftype = classify_type(sent)
        # a leading facility label in the same sentence becomes the name
        name_m = re.search(
            r"((?:Plant|Facility|Site|Center|DC|Warehouse|Distribution Center|"
            r"Fulfillment Center)\s*#?\d*(?:\s*[A-Z][\w&.\-]+){0,3})",
            sent,
        )
        name = name_m.group(1).strip() if name_m else "Unnamed facility"
        facilities.append(Facility(
            name=name,
            facility_type=ftype,
            address=addr,
            city=city, region=region,
            source_url=source_url,
            confidence=_confidence_for(True, ftype != "Unknown", strength),
            status="excluded" if ftype in EXCLUDED_TYPES else "review",
            evidence=sent.strip()[:160],
            extracted_from=crawler,
        ))
    # Career pages with "Location: City, ST" but no full address.
    if not facilities:
        for m in CITY_STATE_RE.finditer(text):
            city, region = m.group(1), m.group(2)
            sent = _sentence_of(text, m.start())
            ftype = classify_type(sent)
            facilities.append(Facility(
                name=f"{city} ({region})",
                facility_type=ftype,
                city=city, region=region,
                source_url=source_url,
                confidence=_confidence_for(False, ftype != "Unknown", strength),
                status="excluded" if ftype in EXCLUDED_TYPES else "review",
                evidence=sent.strip()[:160],
                extracted_from=crawler,
            ))
    return facilities
