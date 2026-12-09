"""International Trade Administration Commission (ITAC) tender scraper.

Confirmed structure: WordPress site, each tender is a "Download" link to a
PDF under /wp-content/uploads/, with the real title/reference/date sitting
in the surrounding row text (e.g. "ITAC 04-2025/2026 TERMS OF REFERENCE
FOR THE APPOINTMENT OF A CO-SOURCED INTERNAL AUDIT SERVICE PROVIDER ...
21-Apr-2026").
"""
from __future__ import annotations

from parser import TenderRecord
from scrapers.base import SiteConfig, scrape_site

DOC_EXTENSIONS = (".pdf", ".doc", ".docx", ".xlsx")


def _link_matches(href: str, text: str) -> bool:
    href_lower = href.lower()
    return "wp-content/uploads" in href_lower and href_lower.endswith(DOC_EXTENSIONS)


CONFIG = SiteConfig(
    source="itac",
    buyer_name="International Trade Administration Commission (ITAC)",
    url="https://itac.org.za/tenders/",
    link_matches=_link_matches,
)


def fetch() -> list[TenderRecord]:
    return scrape_site(CONFIG)
