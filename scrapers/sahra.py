"""South African Heritage Resources Agency (SAHRA) tender scraper.

Confirmed structure: WordPress site, each tender is a link straight to its
own detail page, with the full descriptive title AS the link text (e.g.
"RE-ADVERTISEMENT THE SOUTH AFRICAN HERITAGE RESOURCES AGENCY (SAHRA)
INVITES QUOTATIONS FROM ..."). Filtered on link-text length to exclude the
short nav items ("OPEN TENDERS", "CLOSED TENDERS", etc.).
"""
from __future__ import annotations

from parser import TenderRecord
from scrapers.base import SiteConfig, scrape_site

_NAV_HREFS = {
    "https://www.sahra.org.za/tender-notices/",
    "https://www.sahra.org.za/open-tenders/",
    "https://www.sahra.org.za/closed-tenders/",
    "https://www.sahra.org.za/cancelled-tenders/",
    "https://www.sahra.org.za/Wordpress/contact/",
}


def _link_matches(href: str, text: str) -> bool:
    return (
        href.startswith("https://www.sahra.org.za/")
        and href not in _NAV_HREFS
        and "/category/" not in href
        and len(text) > 40
    )


CONFIG = SiteConfig(
    source="sahra",
    buyer_name="South African Heritage Resources Agency (SAHRA)",
    url="https://www.sahra.org.za/open-tenders/",
    link_matches=_link_matches,
)


def fetch() -> list[TenderRecord]:
    return scrape_site(CONFIG)
