"""Facility Discovery — company-agnostic facility extraction engine.

Mirrors the architecture of oem-parts-research: a single engine fans out over a
fixed set of reusable source crawlers, every finder returns the same dataclass,
and the UI never changes when the data shape changes. Retargeted from parts
pricing to manufacturing / warehouse / distribution / fulfillment facility
discovery for a given company domain.
"""

from .models import Facility, Finding, SourceStatus
from .engine import run_discovery

__all__ = ["Facility", "Finding", "SourceStatus", "run_discovery"]
