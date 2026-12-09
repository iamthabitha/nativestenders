"""One-off: fetch the full HTML of the 8 confirmed external tender pages and
save each to debug_artifacts/ for inspection (uploaded as a workflow
artifact by .github/workflows/debug.yml when that directory exists after
the script runs). Used to study each site's real structure before writing
its scraper module.

Usage: python debug_dump_html.py
"""
from __future__ import annotations

import os
import re

import requests

REQUEST_TIMEOUT_SECONDS = 45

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


def main() -> None:
    out_dir = "debug_artifacts"
    os.makedirs(out_dir, exist_ok=True)

    for name, url in PAGES:
        print(f"Fetching {name}: {url}")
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

        path = os.path.join(out_dir, f"{name}.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(response.text)
        print(f"  Saved {len(response.text)} chars to {path}")

        # Also save a lightly-trimmed version (scripts/styles stripped) to
        # make manual inspection easier without an extra parsing step.
        trimmed = re.sub(r"<script.*?</script>", "", response.text, flags=re.DOTALL | re.IGNORECASE)
        trimmed = re.sub(r"<style.*?</style>", "", trimmed, flags=re.DOTALL | re.IGNORECASE)
        trimmed_path = os.path.join(out_dir, f"{name}_trimmed.html")
        with open(trimmed_path, "w", encoding="utf-8") as f:
            f.write(trimmed)


if __name__ == "__main__":
    main()
