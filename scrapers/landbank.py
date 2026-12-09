"""Land Bank tender scraper -- SharePoint REST API attempt.

Confirmed: the public Tenders page is a "modern" SharePoint list web part
that only renders via client-side JavaScript -- plain HTML fetch shows
literally "It looks like your browser does not have JavaScript enabled."
No scrape of the page itself is possible without a headless browser.

However, the page source did reveal the underlying list's GUID. SharePoint
sometimes exposes its REST API to anonymous requests even when the list
web part itself requires JS to render -- worth trying directly, since it's
one cheap GET. This is a genuine long shot: many SharePoint deployments
lock the _api endpoint to authenticated users even on an otherwise-public
page. If it doesn't work, this returns an empty list and logs why, exactly
like any other scraper failure -- it must never block the rest of the run.

If this never works, Land Bank needs a headless-browser-based scraper
(e.g. Playwright) to proceed -- a meaningfully bigger undertaking than the
other 7 sites, intentionally not attempted here.
"""
from __future__ import annotations

import logging

import requests

from parser import Document, TenderRecord
from scrapers.base import make_ocid

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT_SECONDS = 45
LIST_ID = "211bbead-16eb-40b9-a0c6-3300183ebfe4"
API_URL = (
    f"https://landbank.co.za/Supply-Chain/_api/web/lists(guid'{LIST_ID}')/items"
    "?$expand=AttachmentFiles&$top=200"
)
BUYER_NAME = "Land and Agricultural Development Bank of South Africa (Land Bank)"


def fetch() -> list[TenderRecord]:
    try:
        response = requests.get(
            API_URL,
            timeout=REQUEST_TIMEOUT_SECONDS,
            headers={
                "Accept": "application/json;odata=verbose",
                "User-Agent": "Mozilla/5.0 (compatible; tender-alert-bot/1.0)",
            },
        )
        response.raise_for_status()
        data = response.json()
    except Exception:
        logger.info(
            "Land Bank SharePoint REST API not reachable anonymously "
            "(expected -- this was a long shot). Skipping this source.",
            exc_info=True,
        )
        return []

    items = (data.get("d") or {}).get("results") or data.get("value") or []
    if not items:
        logger.info("Land Bank REST API responded but returned no items.")
        return []

    records: list[TenderRecord] = []
    for item in items:
        title = item.get("Title") or "(untitled Land Bank tender)"
        item_id = str(item.get("Id") or item.get("ID") or title)
        ocid = make_ocid("landbank", item_id)

        closing_date = None
        for key, value in item.items():
            if "closing" in key.lower() and isinstance(value, str):
                closing_date = value
                break

        attachments = (item.get("AttachmentFiles") or {}).get("results") or []
        documents = [
            Document(
                title=att.get("FileName", "Tender document"),
                url=att.get("ServerRelativeUrl", ""),
            )
            for att in attachments
            if att.get("ServerRelativeUrl")
        ]
        if not documents:
            documents = [Document(title=title, url=API_URL)]

        records.append(
            TenderRecord(
                ocid=ocid,
                release_id=ocid,
                release_date=None,
                title=title[:200],
                description=title,
                buyer_name=BUYER_NAME,
                status="unknown",
                date_published=None,
                closing_date=closing_date,
                briefing_date=None,
                briefing_is_compulsory=False,
                has_briefing=False,
                documents=documents,
                amendments=[],
            )
        )

    logger.info("landbank: found %d tender record(s) via REST API", len(records))
    return records
