"""National Credit Regulator (NCR) tender scraper.

Confirmed structure: Joomla site using the "phocadownload" document-manager
component. The download link's own text is generic ("Click to Download ZIP
File") -- the real reference number and title sit two levels up, in the
enclosing <tr>, e.g. "NCR1054112026 Terms of reference (TOR) - The
appointment of a service provider for the supply of rental executive
mobile toilets". base.py's ancestor-walk handles finding that level
automatically (it tries multiple levels and keeps the longest).
"""
from __future__ import annotations

from parser import TenderRecord
from scrapers.base import SiteConfig, scrape_site


def _link_matches(href: str, text: str) -> bool:
    return "phocadownload" in href.lower()


CONFIG = SiteConfig(
    source="ncr",
    buyer_name="National Credit Regulator (NCR)",
    url="https://www.ncr.org.za/index.php/procument/current-tenders",
    link_matches=_link_matches,
)


def fetch() -> list[TenderRecord]:
    return scrape_site(CONFIG)
