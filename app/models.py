"""Data shapes returned by every finder. Same idea as oem-parts providers.py."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# Facility types this system is built to recognize. Office / retail / R&D are
# tracked so they can be EXCLUDED from the official-facility list.
FACILITY_TYPES = (
    "Manufacturing Plant",
    "Warehouse",
    "Distribution Center",
    "Fulfillment Center",
    "Office",           # excluded by default
    "Retail Store",     # excluded by default
    "R&D / Lab",        # excluded by default
    "Unknown",
)

# Types the client does NOT want in the final list.
EXCLUDED_TYPES = {"Office", "Retail Store", "R&D / Lab"}


@dataclass
class Facility:
    """One discovered location, normalized and deduplicated."""

    name: str
    facility_type: str
    address: str = ""
    city: str = ""
    region: str = ""
    country: str = ""
    source_url: str = ""          # exact URL the evidence came from
    confidence: str = "low"       # high | medium | low
    status: str = "review"        # review | confirmed | excluded | failed
    evidence: str = ""            # the snippet / signal that supports the row
    extracted_from: str = ""      # which crawler produced it (html, pdf, career, map)
    dedup_key: str = ""           # set by the engine after normalization

    def is_official(self) -> bool:
        return self.facility_type not in EXCLUDED_TYPES


@dataclass
class Finding:
    """A raw discovery attempt against one source URL."""

    source_url: str
    label: str                    # human label, e.g. "Homepage", "Careers page"
    crawler: str                  # html | sitemap | subdomain | career | pdf | map
    status: str = "review"        # review | confirmed | excluded | failed
    confidence: str = "low"       # high | medium | low
    facilities: list = field(default_factory=list)   # list[Facility]
    note: str = ""                # what happened (incl. failure reason)
    http_status: Optional[int] = None


@dataclass
class SourceStatus:
    """Progress signal for the UI progress bar."""

    url: str
    label: str
    crawler: str
    status: str = "pending"
