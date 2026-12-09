"""One-off: investigate the two problem sites from the first structure pass.

NCR: download links have generic "Click to Download ZIP File" text -- need
to see the raw surrounding markup to find where the real tender title sits
(likely a heading sibling, Joomla phocadownload module pattern).

Land Bank: no tender-like links appeared in the static HTML at all, despite
the page's visible text containing many "tender"/"rfq" keyword hits --
strongly suggests the list loads via JavaScript/REST after page load
(common for "modern" SharePoint list web parts). Check for inline
<script type="application/json"> blocks or REST API references that would
confirm this and reveal a usable data endpoint.

Usage: python debug_dump_html.py
"""
from __future__ import annotations

import re

import requests
from bs4 import BeautifulSoup

REQUEST_TIMEOUT_SECONDS = 45
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; tender-alert-bot research)"}


def investigate_ncr() -> None:
    print("=" * 70)
    print("NCR raw structure around phocadownload links")
    url = "https://www.ncr.org.za/index.php/procument/current-tenders"
    response = requests.get(url, timeout=REQUEST_TIMEOUT_SECONDS, headers=HEADERS)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    count = 0
    for link in soup.find_all("a", href=True):
        if "phocadownload" not in link["href"].lower():
            continue
        count += 1
        if count > 4:
            break
        print(f"\n--- phocadownload link #{count}: {link['href']} ---")
        # Print this link's own outerHTML and its parent's outerHTML, so the
        # real tag structure (classes, sibling headings) is visible directly.
        print("LINK outerHTML:", str(link)[:300])
        parent = link.parent
        print("PARENT tag:", parent.name, parent.get("class"))
        print("PARENT outerHTML (first 1500 chars):", str(parent)[:1500])
        grandparent = parent.parent if parent else None
        if grandparent is not None:
            print("GRANDPARENT tag:", grandparent.name, grandparent.get("class"))
            print("GRANDPARENT text:", " ".join(grandparent.get_text(" ", strip=True).split())[:500])


def investigate_landbank() -> None:
    print("\n" + "=" * 70)
    print("Land Bank: checking for JSON/REST hints in page source")
    url = "https://landbank.co.za/Supply-Chain/Pages/Tenders.aspx"
    response = requests.get(url, timeout=REQUEST_TIMEOUT_SECONDS, headers=HEADERS)
    response.raise_for_status()
    html = response.text

    print(f"Full page length: {len(html)} chars")

    # Look for common SharePoint list web part markers and any REST API URLs.
    rest_hints = re.findall(r'["\'](/[^"\']*_api/[^"\']*)["\']', html)
    print(f"'_api/' REST references found: {len(rest_hints)}")
    for hint in rest_hints[:10]:
        print(f"  {hint}")

    list_id_hints = re.findall(r'listId["\']?\s*[:=]\s*["\']?\{?([0-9a-fA-F\-]{20,})', html)
    print(f"listId-like values found: {list_id_hints[:5]}")

    json_scripts = re.findall(r'<script type="application/json"[^>]*>(.*?)</script>', html, re.DOTALL)
    print(f"<script type=application/json> blocks found: {len(json_scripts)}")
    for block in json_scripts[:2]:
        print(f"  First 300 chars: {block[:300]!r}")

    # Does the raw HTML contain any tender-like text at all (vs. just nav/chrome)?
    soup = BeautifulSoup(html, "html.parser")
    body_text = " ".join(soup.get_text(" ", strip=True).split())
    idx = body_text.lower().find("rfq")
    print(f"\nFirst 'rfq' mention in body text at char {idx}:")
    if idx >= 0:
        print(f"  Context: {body_text[max(0, idx-150):idx+350]!r}")


if __name__ == "__main__":
    investigate_ncr()
    investigate_landbank()
