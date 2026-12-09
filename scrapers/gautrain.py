"""Gautrain Management Agency tender scraper.

Confirmed structure: SharePoint-hosted page (server-rendered, despite a
"browser doesn't have JavaScript" banner elsewhere on the page -- the list
content itself is present in the static HTML). Each row explicitly labels
its fields in plain text: "Tender Number:", "Date Posted:", "Compulsory
Briefing Session:", "Closing Date:" -- extracted directly via
extract_labeled_field, no PDF text-scanning needed for the briefing here.
"""
from __future__ import annotations

from parser import TenderRecord
from scrapers.base import SiteConfig, scrape_site

DOC_EXTENSIONS = (".pdf", ".doc", ".docx", ".xlsx")


def _link_matches(href: str, text: str) -> bool:
    return href.lower().endswith(DOC_EXTENSIONS)


CONFIG = SiteConfig(
    source="gautrain",
    buyer_name="Gautrain Management Agency",
    url="https://gma.gautrain.co.za/scm/Pages/issued-tenders.html",
    link_matches=_link_matches,
)


def fetch() -> list[TenderRecord]:
    return scrape_site(CONFIG)
