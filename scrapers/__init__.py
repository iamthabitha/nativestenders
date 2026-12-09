"""Registry of all external (non-OCDS) tender source scrapers.

Each entry is (source_name, fetch_function) where fetch_function() ->
list[TenderRecord]. main.py calls every one of these in addition to the
central eTenders OCDS feed, with each wrapped so a single source's failure
never blocks the others or the underlying OCDS results.
"""
from __future__ import annotations

from typing import Callable

from parser import TenderRecord

from scrapers import gautrain, hsrc, itac, landbank, ncr, ngb, sabc, sahra

ALL_SCRAPERS: list[tuple[str, Callable[[], list[TenderRecord]]]] = [
    ("itac", itac.fetch),
    ("gautrain", gautrain.fetch),
    ("sahra", sahra.fetch),
    ("sabc", sabc.fetch),
    ("ngb", ngb.fetch),
    ("hsrc", hsrc.fetch),
    ("ncr", ncr.fetch),
    ("landbank", landbank.fetch),
]
