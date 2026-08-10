"""Orchestrator: fan out over discovered sources, extract, dedup, grade.

Same shape as oem-parts search.py: a fixed set of jobs, parallel where safe,
one bad source never kills the run, every result carries confidence + status.
"""

from __future__ import annotations

import hashlib
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict
from typing import Callable, Optional
from urllib.parse import urlparse

from .crawl import discover_sources, fetch
from .extract import (
    extract_from_career, extract_from_html, extract_from_map, extract_from_pdf,
    EXTRACTORS,
)
from .models import Facility, Finding, SourceStatus

MAX_WORKERS = int(__import__("os").getenv("MAX_WORKERS", "8"))


def _norm_key(fac: Facility) -> str:
    """Dedup key: address + city. Name drift must NOT split one site into rows.

    Two mentions of the same plant (different labels, or one with no label)
    collapse to a single row.
    """
    addr = re.sub(r"[^a-z0-9]", "", (fac.address or "").lower())[:40]
    city = re.sub(r"[^a-z0-9]", "", (fac.city or "").lower())[:20]
    key = f"{addr}|{city}"
    if not addr and not city:
        # nothing to dedupe on; hash the source so it stays unique
        key = hashlib.md5(fac.source_url.encode()).hexdigest()
    return key


def _extract_for(finding: SourceStatus) -> Finding:
    text, status, err = fetch(finding.url)
    facs: list = []
    note = ""
    if err or status != 200 or not text:
        return Finding(
            source_url=finding.url, label=finding.label, crawler=finding.crawler,
            status="failed", confidence="low",
            note=err or f"HTTP {status}", http_status=status,
        )
    try:
        extractor = EXTRACTORS.get(finding.crawler, extract_from_html)
        if finding.crawler == "pdf":
            facs = extract_from_pdf(text, finding.url)
        elif finding.crawler == "career":
            facs = extract_from_career(text, finding.url)
        elif finding.crawler == "map":
            facs = extract_from_map(text, finding.url)
        else:
            facs = extractor(text, finding.url, finding.label)
        note = f"{len(facs)} candidate(s)"
    except Exception as exc:
        return Finding(
            source_url=finding.url, label=finding.label, crawler=finding.crawler,
            status="failed", confidence="low", note=f"extract error: {exc}",
        )
    conf = "low"
    if facs:
        conf = max((f.confidence for f in facs), key=lambda c: {"low": 0, "medium": 1, "high": 2}[c])
    status_out = "review"
    if any(f.status == "excluded" for f in facs) and not any(
        f.status == "review" for f in facs
    ):
        status_out = "excluded"
    return Finding(
        source_url=finding.url, label=finding.label, crawler=finding.crawler,
        status=status_out, confidence=conf, facilities=facs, note=note,
        http_status=status,
    )


def run_discovery(
    domain: str,
    company: str = "",
    max_sources: int = 12,
    use_parallel: bool = True,
    progress: Optional[Callable] = None,
) -> dict:
    """Run the full discovery. Returns a result dict for the UI.

    progress: optional callable(done, total, label)
    """
    started = time.time()
    sources = discover_sources(domain, max_sources=max_sources)
    total = len(sources)
    findings: list = []
    done = 0

    def _tick(f: Finding, label: str):
        nonlocal done
        done += 1
        if progress:
            progress(done, total, label)

    if use_parallel and total > 1:
        with ThreadPoolExecutor(max_workers=min(MAX_WORKERS, total)) as pool:
            futs = {pool.submit(_extract_for, s): s for s in sources}
            for fut in as_completed(futs):
                s = futs[fut]
                try:
                    res = fut.result()
                except Exception as exc:
                    res = Finding(
                        source_url=s.url, label=s.label, crawler=s.crawler,
                        status="failed", confidence="low", note=str(exc),
                    )
                findings.append(res)
                _tick(res, s.label)
    else:
        for s in sources:
            findings.append(_extract_for(s))
            _tick(findings[-1], s.label)

    # Flatten + dedup facilities.
    raw: list = []
    for fnd in findings:
        raw.extend(fnd.facilities)
    deduped: dict = {}
    for fac in raw:
        fac.dedup_key = _norm_key(fac)
        if fac.dedup_key in deduped:
            # keep the higher-confidence copy; merge evidence
            existing = deduped[fac.dedup_key]
            order = {"low": 0, "medium": 1, "high": 2}
            if order[fac.confidence] > order[existing.confidence]:
                deduped[fac.dedup_key] = fac
        else:
            deduped[fac.dedup_key] = fac
    facilities = list(deduped.values())

    official = [f for f in facilities if f.is_official()]
    excluded = [f for f in facilities if not f.is_official()]
    failed = [f for f in findings if f.status == "failed"]

    return {
        "domain": domain,
        "company": company,
        "sources_scanned": total,
        "sources_failed": len(failed),
        "total_found": len(facilities),
        "official_count": len(official),
        "excluded_count": len(excluded),
        "elapsed": round(time.time() - started, 1),
        "findings": findings,
        "facilities": facilities,
        "official": official,
        "excluded": excluded,
    }
