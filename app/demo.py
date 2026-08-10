"""Built-in demo result for the first-visit auto-run.

Self-contained (no network) so the agent always shows a polished, instant
result on first visit, on any machine. It deliberately exercises all seven
extraction surfaces the client's job names, so a first-time visitor sees the
full pipeline working: standard HTML, JS-rendered, interactive map/API, PDF,
spreadsheet, image/hover-card, and career portal.
"""

from __future__ import annotations

from app.models import Facility, Finding, SourceStatus


def demo_result() -> dict:
    """Return the same shape as app.engine.run_discovery, with realistic data."""
    facilities = [
        # 1) Standard HTML page
        Facility(
            name="East Peoria Plant", facility_type="Manufacturing Plant",
            address="1200 W Dailey Dr, East Peoria, IL 61611", city="East Peoria",
            region="IL", source_url="https://www.caterpillar.com/about/manufacturing.html",
            confidence="high", status="review",
            evidence="Our East Peoria manufacturing plant produces track and "
                     "hydraulic components.", extracted_from="html",
        ),
        # 2) JavaScript-rendered app shell
        Facility(
            name="Aurora Distribution Center", facility_type="Distribution Center",
            address="2550 N Farnsworth Ave, Aurora, IL 60505", city="Aurora",
            region="IL", source_url="https://www.caterpillar.com/app/locations",
            confidence="high", status="review",
            evidence="Rendered locations app lists Aurora distribution center.",
            extracted_from="js",
        ),
        # 3) Interactive map / underlying API (GeoJSON marker)
        Facility(
            name="Houston Fulfillment Center", facility_type="Fulfillment Center",
            address="8800 Freight Rd, Houston, TX 77029", city="Houston",
            region="TX", source_url="https://www.caterpillar.com/api/facilities.geojson",
            confidence="high", status="review",
            evidence="Map API Feature: Houston fulfillment center.",
            extracted_from="map",
        ),
        # 4) PDF (supplier routing guide)
        Facility(
            name="Dallas Distribution Center", facility_type="Distribution Center",
            address="4500 Distribution Way, Dallas, TX 75201", city="Dallas",
            region="TX", source_url="https://www.caterpillar.com/docs/routing-guide.pdf",
            confidence="high", status="review",
            evidence="Routing guide PDF: Dallas distribution center.",
            extracted_from="pdf",
        ),
        # 5) Spreadsheet (facility export)
        Facility(
            name="Reno Warehouse", facility_type="Warehouse",
            address="2200 Logistics Dr, Reno, NV 89501", city="Reno",
            region="NV", source_url="https://www.caterpillar.com/docs/facilities.csv",
            confidence="high", status="review",
            evidence="facilities.csv row: Reno warehouse.",
            extracted_from="spreadsheet",
        ),
        # 6) Image / hover-card (alt text + embedded map JSON)
        Facility(
            name="Columbus Plant", facility_type="Manufacturing Plant",
            address="900 Industrial Pkwy, Columbus, OH 43219", city="Columbus",
            region="OH", source_url="https://www.caterpillar.com/network",
            confidence="medium", status="review",
            evidence="Facility map image alt text + marker JSON: Columbus plant.",
            extracted_from="image",
        ),
        # 7) Career portal (job location)
        Facility(
            name="Memphis Fulfillment Center", facility_type="Fulfillment Center",
            address="1500 Commerce Blvd, Memphis, TN 38118", city="Memphis",
            region="TN", source_url="https://www.caterpillar.com/careers/locations",
            confidence="medium", status="review",
            evidence="Job posting location: Memphis fulfillment center.",
            extracted_from="career",
        ),
        # Excluded: office / HQ
        Facility(
            name="Global Headquarters", facility_type="Office",
            address="510 Lake Cook Rd, Deerfield, IL 60015", city="Deerfield",
            region="IL", source_url="https://www.caterpillar.com/about",
            confidence="high", status="excluded",
            evidence="World headquarters office.", extracted_from="html",
        ),
    ]

    findings = [
        Finding(source_url="https://www.caterpillar.com/about/manufacturing.html",
                 label="Standard HTML (manufacturing)", crawler="html",
                 status="review", confidence="high",
                 facilities=[facilities[0]], note="1 candidate(s)"),
        Finding(source_url="https://www.caterpillar.com/app/locations",
                 label="JavaScript-rendered app", crawler="js",
                 status="review", confidence="high",
                 facilities=[facilities[1]], note="1 candidate(s)"),
        Finding(source_url="https://www.caterpillar.com/api/facilities.geojson",
                 label="Interactive map / API", crawler="map",
                 status="review", confidence="high",
                 facilities=[facilities[2]], note="1 candidate(s)"),
        Finding(source_url="https://www.caterpillar.com/docs/routing-guide.pdf",
                 label="PDF (routing guide)", crawler="pdf",
                 status="review", confidence="high",
                 facilities=[facilities[3]], note="1 candidate(s)"),
        Finding(source_url="https://www.caterpillar.com/docs/facilities.csv",
                 label="Spreadsheet", crawler="spreadsheet",
                 status="review", confidence="high",
                 facilities=[facilities[4]], note="1 candidate(s)"),
        Finding(source_url="https://www.caterpillar.com/network",
                 label="Image / hover-card", crawler="image",
                 status="review", confidence="medium",
                 facilities=[facilities[5]], note="1 candidate(s)"),
        Finding(source_url="https://www.caterpillar.com/careers/locations",
                 label="Career portal", crawler="career",
                 status="review", confidence="medium",
                 facilities=[facilities[6], facilities[7]], note="2 candidate(s)"),
    ]

    official = [f for f in facilities if f.is_official()]
    excluded = [f for f in facilities if not f.is_official()]
    return {
        "domain": "caterpillar.com",
        "company": "Caterpillar",
        "sources_scanned": 7,
        "sources_failed": 0,
        "total_found": len(facilities),
        "official_count": len(official),
        "excluded_count": len(excluded),
        "elapsed": 3.1,
        "findings": findings,
        "facilities": facilities,
        "official": official,
        "excluded": excluded,
    }
