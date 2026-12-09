"""South African Broadcasting Corporation (SABC) tender scraper.

Confirmed structure: WordPress site, each tender is a link to its own
"/sabc/product/..." detail page, with the full reference number + title as
the link text (e.g. "RFQ/CE/2026/10254490/56: APPOINTMENT OF A SUITABLE
TOTAL VIDEO MEASUREMENT (TVM) AUDIENCE ANALYSIS SOFTWARE SUPPLIER...").
Also cross-posted to the central eTenders portal in many cases, so some
overlap with the OCDS feed is expected and fine (dedup happens on ocid,
which differs per source, so this may occasionally alert twice for the
same real-world tender -- an acceptable tradeoff over missing it).
"""
from __future__ import annotations

from parser import TenderRecord
from scrapers.base import SiteConfig, scrape_site


def _link_matches(href: str, text: str) -> bool:
    return "/sabc/product/" in href


CONFIG = SiteConfig(
    source="sabc",
    buyer_name="South African Broadcasting Corporation (SABC)",
    url="https://www.sabc.co.za/sabc/tender-search/",
    link_matches=_link_matches,
)


def fetch() -> list[TenderRecord]:
    return scrape_site(CONFIG)
