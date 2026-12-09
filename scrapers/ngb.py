"""National Gambling Board (NGB) tender scraper.

Confirmed structure: WordPress site, each tender is a direct PDF link under
/wp-content/uploads/ with the full descriptive title as the link text
(e.g. "INVITATION TO SUBMIT A PROPOSAL FOR: NGB 001(2020/2021): INTERNAL
AUDIT SERVICES FOR A PERIOD OF THREE (03) YEARS"). Filtered on link-text
length to skip unrelated policy PDFs (Service Delivery Standards, Gambling
Policy) that happen to live in the same uploads folder -- those have short
generic link text and wouldn't match tender keywords anyway, but excluding
them keeps the scraped list cleaner.
"""
from __future__ import annotations

from parser import TenderRecord
from scrapers.base import SiteConfig, scrape_site

DOC_EXTENSIONS = (".pdf", ".doc", ".docx", ".xlsx")


def _link_matches(href: str, text: str) -> bool:
    href_lower = href.lower()
    return (
        "wp-content/uploads" in href_lower
        and href_lower.endswith(DOC_EXTENSIONS)
        and len(text) > 30
    )


CONFIG = SiteConfig(
    source="ngb",
    buyer_name="National Gambling Board",
    url="https://www.ngb.org.za/procurement/advertised/",
    link_matches=_link_matches,
)


def fetch() -> list[TenderRecord]:
    return scrape_site(CONFIG)
