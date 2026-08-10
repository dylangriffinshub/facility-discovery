"""Company-agnostic source discovery.

Given a root domain, find the set of official pages worth scanning. No
per-company code: the same heuristics run for any company. Stops after a
defined number of official sources rather than open-ended research.
"""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

import requests
from .models import Finding, SourceStatus

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; FacilityDiscovery/1.0; +https://example.com/bot)"
    )
}

CAREER_PATHS = [
    "/careers", "/careers/", "/jobs", "/jobs/", "/about/careers",
    "/company/careers", "/work-with-us", "/join-us",
]
PDF_LINK_RE = re.compile(r'href=["\']([^"\']+\.pdf)["\']', re.IGNORECASE)
SPREADSHEET_LINK_RE = re.compile(
    r'href=["\']([^"\']+\.(?:csv|xlsx?|tsv))["\']', re.IGNORECASE)
SITEMAP_LINK_RE = re.compile(r'<loc>([^<]+\.xml)</loc>', re.IGNORECASE)

# Common subdomains that often host facility / location content.
SUBDOMAIN_GUESSES = [
    "www", "locations", "facilities", "plants", "warehouses", "distribution",
    "logistics", "ops", "operations", "supply", "supplier", "portal", "careers",
]

# Supplier portals / routing guides often list facility addresses.
SUPPLIER_PATHS = [
    "/suppliers", "/supplier-portal", "/routing-guide", "/logistics",
    "/distribution-network", "/network", "/locations",
]


def _same_domain(url: str, root: str) -> bool:
    try:
        return urlparse(url).netloc.endswith(root) or urlparse(url).netloc == root
    except Exception:
        return False


def fetch(url: str, timeout: int = 20) -> tuple:
    """Return (text, http_status, error). Text is raw HTML."""
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
        return r.text, r.status_code, None
    except requests.RequestException as exc:
        return "", 0, str(exc)


def discover_sources(domain: str, max_sources: int = 12) -> list:
    """Build the ordered list of source URLs to scan for one company.

    Returns list[SourceStatus] (pending). The engine consumes these.
    """
    root = domain if domain.startswith("http") else f"https://{domain}"
    netloc = urlparse(root).netloc
    base = f"{urlparse(root).scheme}://{netloc}"

    sources: list = []
    seen: set = set()

    def add(url: str, label: str, crawler: str):
        u = url.split("#")[0].rstrip("/")
        if u in seen or not u.startswith("http"):
            return
        seen.add(u)
        sources.append(SourceStatus(url=u, label=label, crawler=crawler))

    # 1. Homepage
    home_text, home_status, home_err = fetch(base)
    add(base, "Homepage", "html")
    if home_status != 200:
        # try http
        alt = f"http://{netloc}"
        add(alt, "Homepage (http)", "html")

    # 2. Sitemap (facility pages often listed here)
    for sm in ("/sitemap.xml", "/sitemap_index.xml"):
        t, st, _ = fetch(base + sm)
        if st == 200 and t:
            for m in SITEMAP_LINK_RE.finditer(t):
                add(m.group(1), "Sitemap URL", "sitemap")
            # also pull same-domain page links
            for lm in re.finditer(r'<loc>([^<]+)</loc>', t):
                if _same_domain(lm.group(1), netloc) and re.search(
                    r"location|facilit|plant|warehouse|contact|about|career",
                    lm.group(1), re.IGNORECASE,
                ):
                    add(lm.group(1), "Sitemap page", "html")

    # 3. Career / jobs pages (real work-site locations live here)
    for p in CAREER_PATHS:
        add(base + p, f"Careers ({p})", "career")

    # 3b. Supplier portals / routing guides (facility addresses for logistics)
    for p in SUPPLIER_PATHS:
        add(base + p, f"Supplier/Routing ({p})", "html")

    # 4. Subdomain guesses
    for sub in SUBDOMAIN_GUESSES:
        add(f"https://{sub}.{netloc}", f"Subdomain {sub}", "subdomain")

    # 5. PDFs + spreadsheets linked from homepage
    if home_text:
        for m in PDF_LINK_RE.finditer(home_text):
            add(urljoin(base, m.group(1)), "PDF", "pdf")
        for m in SPREADSHEET_LINK_RE.finditer(home_text):
            add(urljoin(base, m.group(1)), "Spreadsheet", "spreadsheet")

    # 6. Interactive maps / underlying APIs (embedded GeoJSON or map endpoints)
    for m in re.finditer(
        r'(?:src|data-|href)=["\']([^"\']*(?:map|geojson|/api/|locations\.json)[^"\']*)["\']',
        home_text or "",
    ):
        add(urljoin(base, m.group(1)), "Map/API", "map")

    # 7. JavaScript-rendered app shells (SPA) — flagged for the renderer
    for m in re.finditer(
        r'(?:src|href)=["\']([^"\']*(?:/app/|/locations|/network)[^"\']*)["\']',
        home_text or "",
    ):
        add(urljoin(base, m.group(1)), "JS app", "js")

    # respect the cap: official sources only (drop raw subdomain guesses that
    # duplicate the root, keep ordered by likely value)
    official = [s for s in sources if s.crawler != "subdomain"][:max_sources]
    subs = [s for s in sources if s.crawler == "subdomain"]
    combined = (official + subs)[:max_sources]
    return combined
