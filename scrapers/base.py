"""Shared engine for scraping government/SOE sites that run their own
separate tender page outside the central eTenders OCDS feed.

Confirmed pattern across ITAC, Gautrain, SAHRA, SABC, NGB, HSRC, and NCR
(six WordPress/custom-CMS sites plus one Joomla site): each tender is
represented by one or more <a> tags (a PDF/doc download, or a link to a
detail page) sitting inside a row/card/list-item whose surrounding text
holds the real title, reference number, and dates. There's no JSON API,
so this walks the DOM looking for that surrounding text.

Deliberately NOT a generic "scrape anything" framework -- every site here
was individually confirmed reachable via a plain GET (no login wall, no
JS-only rendering, no bot-blocking) before being added. A site that turns
out to need a headless browser or hits a 403 doesn't belong here.
"""
from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass
from typing import Callable

import requests
from bs4 import BeautifulSoup

from parser import Document, TenderRecord

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT_SECONDS = 45
USER_AGENT = "Mozilla/5.0 (compatible; tender-alert-bot/1.0; +https://github.com/iamthabitha/nativestenders)"
MAX_CONTEXT_CHARS = 600
MIN_CONTEXT_CHARS = 15

# Matches "Label Name:" followed by its value, stopping at the next such
# label or end of string. Used for sites (so far: Gautrain) that spell out
# "Tender Number:", "Closing Date:", "Compulsory Briefing Session:" etc.
# directly in the row text. Each label word must be Title Case (a capital
# followed by lowercase) or a short all-lowercase connector ("for", "to"),
# not a run of ALL-CAPS prose -- otherwise surrounding ALL-CAPS tender
# titles (common on these sites) get swallowed into the "label" itself.
_LABEL_WORD = r"(?:[A-Z][a-z]+|[a-z]{1,4})"
_LABEL_VALUE_RE = re.compile(
    rf"((?:{_LABEL_WORD}\s+){{0,4}}{_LABEL_WORD}):\s*"
    rf"(.*?)(?=(?:(?:{_LABEL_WORD}\s+){{0,4}}{_LABEL_WORD}:)|$)"
)


@dataclass
class SiteConfig:
    source: str  # short tag, e.g. "itac" -- used in the synthesized ocid
    buyer_name: str  # full entity name shown in the email as "Organ of state"
    url: str
    link_matches: Callable[[str, str], bool]  # (href, link_text) -> bool


def fetch_html(url: str) -> BeautifulSoup:
    response = requests.get(
        url,
        timeout=REQUEST_TIMEOUT_SECONDS,
        headers={"User-Agent": USER_AGENT},
    )
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


def make_ocid(source: str, unique_key: str) -> str:
    digest = hashlib.sha1(unique_key.encode("utf-8", errors="ignore")).hexdigest()[:16]
    return f"scraper-{source}-{digest}"


def _clean_text(text: str) -> str:
    return " ".join(text.split())


def _best_ancestor_text(tag) -> str:
    """Walk up ancestor levels (closest first) and return the first one that
    adds real content beyond the link's own text -- confirmed by testing
    against real pages that the right level varies (ITAC's immediate parent
    already holds the full title; NCR's parent is just the link's own
    "Click to Download" text and needs the grandparent instead).

    Deliberately NOT "pick the longest text in range": that over-walks past
    the correct row and merges in sibling tenders once it reaches a shared
    ancestor (confirmed by testing -- two separate tender rows under a
    common parent would otherwise collapse into one)."""
    own_text = _clean_text(tag.get_text(" ", strip=True))
    last_in_range = None
    node = tag
    for _ in range(5):
        if node is None:
            break
        text = _clean_text(node.get_text(" ", strip=True))
        if MIN_CONTEXT_CHARS <= len(text) <= MAX_CONTEXT_CHARS:
            last_in_range = text
            if len(text) > len(own_text) + 5:
                return text
        node = node.parent

    return last_in_range or own_text or "(no text found)"


def extract_labeled_field(text: str, label: str) -> str | None:
    """Find "label: value" (case-insensitive) in text, e.g.
    extract_labeled_field(row, "Closing Date") on
    "... Closing Date: 13 DECEMBER 2019 at 11H00 Successful Bid ..."
    -> "13 DECEMBER 2019 at 11H00"."""
    for match_label, value in _LABEL_VALUE_RE.findall(text):
        if match_label.strip().lower() == label.strip().lower():
            return value.strip() or None
    return None


def scrape_site(config: SiteConfig) -> list[TenderRecord]:
    """Fetch the page, find matching links, group them by their shared row
    context (so a tender with 3 attached documents becomes 1 TenderRecord
    with 3 documents, not 3 separate records), and build a TenderRecord per
    group. Returns [] on any failure -- a broken site must never take down
    the whole run."""
    try:
        soup = fetch_html(config.url)
    except requests.RequestException:
        logger.warning("Could not fetch %s (%s)", config.source, config.url, exc_info=True)
        return []

    groups: dict[str, dict] = {}
    order: list[str] = []

    for link in soup.find_all("a", href=True):
        href = link["href"]
        text = _clean_text(link.get_text(" ", strip=True))
        if not config.link_matches(href, text):
            continue

        context = _best_ancestor_text(link)
        key = context
        if key not in groups:
            groups[key] = {"context": context, "docs": []}
            order.append(key)
        groups[key]["docs"].append((href, text))

    records: list[TenderRecord] = []
    for key in order:
        group = groups[key]
        context = group["context"]
        docs = [
            Document(title=text or "Tender document", url=href)
            for href, text in group["docs"]
        ]

        closing_date = extract_labeled_field(context, "Closing Date")
        briefing_date = extract_labeled_field(context, "Compulsory Briefing Session")
        date_published = extract_labeled_field(context, "Date Posted")
        tender_number = extract_labeled_field(context, "Tender Number")

        ocid = make_ocid(config.source, tender_number or docs[0].url)

        records.append(
            TenderRecord(
                ocid=ocid,
                release_id=ocid,
                release_date=None,
                title=context[:200],
                description=context,
                buyer_name=config.buyer_name,
                status="unknown",
                date_published=date_published,
                closing_date=closing_date,
                briefing_date=briefing_date,
                briefing_is_compulsory=briefing_date is not None,
                has_briefing=briefing_date is not None,
                documents=docs,
                amendments=[],
            )
        )

    logger.info("%s: found %d tender record(s)", config.source, len(records))
    return records
