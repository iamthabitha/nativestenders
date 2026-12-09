"""One-off: directly fetch candidate tender-portal URLs for ~15 South African
government/SOE entities, found via web research, to replace snippet-based
guesses with real HTTP status + actual page content.

Background: user wants to widen coverage beyond the central eTenders OCDS
feed to agencies that run their own separate tender pages. Web-search-based
research identified plausible URLs, but could not confirm any of them by
actually loading the page (sandboxed research environments couldn't reach
these domains). This script runs where we know outbound HTTPS works (same
path used for downloading tender PDFs already) to get ground truth: does the
URL resolve, what's actually there, and does it look like a static scrapable
list of tenders or something else (JS app shell, login wall, 404).

Usage: python debug_check_external_sites.py
"""
from __future__ import annotations

import re

import requests

REQUEST_TIMEOUT_SECONDS = 30

CANDIDATES: list[tuple[str, str]] = [
    ("SANRAL", "https://www.nra.co.za/sanral-tenders"),
    ("HSRC", "https://hsrc.ac.za/tenders/"),
    ("SABC", "https://www.sabc.co.za/sabc/tenders/"),
    ("RTMC", "https://www.rtmc.co.za/index.php/tenders/tenders/open-bids"),
    ("Coega (guess 1)", "https://www.coega.co.za/tenders"),
    ("Coega (guess 2)", "https://www.coega.co.za/current-tenders"),
    ("SAHRA", "https://www.sahra.org.za/open-tenders/"),
    ("National Gambling Board", "https://www.ngb.org.za/procurement/advertised/"),
    ("Land Bank", "https://landbank.co.za/Supply-Chain/Pages/Tenders.aspx"),
    ("Dube TradePort", "https://www.dubetradeport.co.za/Pages/Tenders/About-Procurement"),
    ("Gautrain", "https://gma.gautrain.co.za/scm/Pages/issued-tenders.html"),
    ("NCR", "https://www.ncr.org.za/index.php/procument/current-tenders"),
    ("HDA", "https://thehda.co.za/tenders/open-tenders"),
    ("ITAC", "https://www.itac.org.za/pages/about-itac/tenders"),
    ("IRBA", "https://www.irba.co.za/library/procurement"),
    ("Telkom (expect login wall)", "https://group.telkom.co.za/about-us/procurement.html"),
]

TENDER_KEYWORDS = ["tender", "bid", "rfq", "rfp", "procurement", "quotation", "scm"]


def _strip_html(html: str) -> str:
    text = re.sub(r"<script.*?</script>", " ", html, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def main() -> None:
    for name, url in CANDIDATES:
        print("=" * 70)
        print(f"{name}: {url}")
        try:
            response = requests.get(
                url,
                timeout=REQUEST_TIMEOUT_SECONDS,
                headers={"User-Agent": "Mozilla/5.0 (compatible; tender-alert-bot research)"},
                allow_redirects=True,
            )
        except requests.RequestException as exc:
            print(f"  REQUEST FAILED: {exc}")
            continue

        print(f"  HTTP {response.status_code} (final URL: {response.url})")
        print(f"  Content-Type: {response.headers.get('content-type')}")
        print(f"  Content-Length: {len(response.content)} bytes")

        if response.status_code != 200:
            continue

        text = _strip_html(response.text)
        hits = {kw: text.lower().count(kw) for kw in TENDER_KEYWORDS if kw in text.lower()}
        print(f"  Tender-keyword hits: {hits}")
        print(f"  First 500 chars of visible text: {text[:500]!r}")


if __name__ == "__main__":
    main()
