"""One-off: fetch each of the 8 confirmed external tender pages and print
their actual tender/document links (not raw HTML) to stdout, so the real
list structure can be read straight from the GitHub Actions job log.
(Artifact upload/download is blocked by this session's egress proxy -- a
different storage domain than the one allowed -- so printing to the log,
already a proven-working path, replaces it.)

For each page, prints:
  - every <a> tag whose href looks like a document (.pdf/.doc/.docx/.xlsx)
    or whose link text contains a tender-ish word (tender/bid/rfq/rfp/scm)
  - the nearest enclosing row/list-item's visible text, to show what
    metadata (reference number, closing date, title) sits next to each link

Usage: python debug_dump_html.py
"""
from __future__ import annotations

import re

import requests
from bs4 import BeautifulSoup

REQUEST_TIMEOUT_SECONDS = 45
DOC_EXTENSIONS = (".pdf", ".doc", ".docx", ".xlsx", ".xls")
TEXT_HINTS = ("tender", "bid", "rfq", "rfp", "scm", "quotation", "advert")

PAGES: list[tuple[str, str]] = [
    ("itac", "https://itac.org.za/tenders/"),
    ("gautrain", "https://gma.gautrain.co.za/scm/Pages/issued-tenders.html"),
    ("landbank", "https://landbank.co.za/Supply-Chain/Pages/Tenders.aspx"),
    ("ncr", "https://www.ncr.org.za/index.php/procument/current-tenders"),
    ("hsrc", "https://hsrc.ac.za/tenders/"),
    ("sahra", "https://www.sahra.org.za/open-tenders/"),
    ("sabc", "https://www.sabc.co.za/sabc/tender-search/"),
    ("ngb", "https://www.ngb.org.za/procurement/advertised/"),
]


def _row_text(tag) -> str:
    """Walk up a couple of ancestors to find a reasonably-sized block of
    visible text around this link -- usually the table row / list item /
    card that holds the title, reference number, and closing date."""
    node = tag
    for _ in range(4):
        if node.parent is None:
            break
        node = node.parent
        text = " ".join(node.get_text(" ", strip=True).split())
        if 20 < len(text) < 400:
            return text
    text = " ".join(tag.get_text(" ", strip=True).split())
    return text or "(no text)"


def main() -> None:
    for name, url in PAGES:
        print("=" * 70)
        print(f"{name}: {url}")
        try:
            response = requests.get(
                url,
                timeout=REQUEST_TIMEOUT_SECONDS,
                headers={"User-Agent": "Mozilla/5.0 (compatible; tender-alert-bot research)"},
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            print(f"  FAILED: {exc}")
            continue

        soup = BeautifulSoup(response.text, "html.parser")
        links = soup.find_all("a", href=True)
        print(f"  Total <a> tags: {len(links)}")

        matches = []
        seen_hrefs = set()
        for link in links:
            href = link["href"]
            text = link.get_text(" ", strip=True)
            href_lower = href.lower()
            text_lower = text.lower()
            is_doc = href_lower.endswith(DOC_EXTENSIONS)
            has_hint = any(h in text_lower or h in href_lower for h in TEXT_HINTS)
            if (is_doc or has_hint) and href not in seen_hrefs:
                seen_hrefs.add(href)
                matches.append((href, text, _row_text(link)))

        print(f"  Matching tender/document links: {len(matches)}")
        for href, text, context in matches[:40]:
            print(f"    HREF: {href}")
            print(f"    LINK TEXT: {text!r}")
            print(f"    ROW CONTEXT: {context!r}")
            print("    ---")

        if len(matches) > 40:
            print(f"    ... and {len(matches) - 40} more (truncated)")


if __name__ == "__main__":
    main()
