"""Human Sciences Research Council (HSRC) tender scraper.

Confirmed structure: WordPress site with separate sub-sections for adverts,
bid awards, and bidder lists. Each real entry links to its own detail page
under /tenders/<section>/<slug>/ with a descriptive title as link text;
filtered to exclude the short hub/nav links (e.g. "https://hsrc.ac.za/
tenders/bid-award" with no further slug, text "Bid award").
"""
from __future__ import annotations

from parser import TenderRecord
from scrapers.base import SiteConfig, scrape_site


def _link_matches(href: str, text: str) -> bool:
    return (
        href.startswith("https://hsrc.ac.za/tenders/")
        and href.rstrip("/").count("/") >= 5
        and len(text) > 15
    )


CONFIG = SiteConfig(
    source="hsrc",
    buyer_name="Human Sciences Research Council (HSRC)",
    url="https://hsrc.ac.za/tenders/",
    link_matches=_link_matches,
)


def fetch() -> list[TenderRecord]:
    return scrape_site(CONFIG)
