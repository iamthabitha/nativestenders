import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bs4 import BeautifulSoup

from scrapers.base import SiteConfig, extract_labeled_field, scrape_site


def test_extract_labeled_field_gautrain_style():
    text = (
        "PROVISION TO UNDERTAKE TRANSPORT DEMAND MODELLING Tender Number: "
        "GMA/011/19 Date Posted: 22 NOVEMBER 2019 Compulsory Briefing Session: "
        "27 NOVEMBER 2019 AT 12H00 Last Date for Enquiries: 11 DECEMBER 2019 "
        "Closing Date: 13 DECEMBER 2019 at 11H00 Successful Bid"
    )
    assert extract_labeled_field(text, "Tender Number") == "GMA/011/19"
    # The last label in a block has nothing after it to stop at except the
    # true end of the text, so trailing non-labeled text (a following link's
    # text, in the real page) gets swallowed too -- known, acceptable, since
    # the full description is shown in the email regardless.
    assert extract_labeled_field(text, "Closing Date") == "13 DECEMBER 2019 at 11H00 Successful Bid"
    assert (
        extract_labeled_field(text, "Compulsory Briefing Session")
        == "27 NOVEMBER 2019 AT 12H00"
    )
    assert extract_labeled_field(text, "Nonexistent Label") is None


# Mirrors the real structure confirmed against ITAC: a document link's own
# text is generic ("Download"), with the real title/reference/date in an
# ancestor block a few levels up.
ITAC_STYLE_HTML = """
<html><body>
<div class="tender-item">
  <p>Awarded Tenders , Bids Received , Closed Tenders</p>
  <h3>ITAC 04-2025/2026 TERMS OF REFERENCE FOR THE APPOINTMENT OF A SERVICE PROVIDER</h3>
  <span>21-Apr-2026</span>
  <a href="https://itac.org.za/wp-content/uploads/example.pdf">Download</a>
</div>
<div class="tender-item">
  <h3>ITAC 05-2025/2026 ANOTHER TENDER ENTIRELY ABOUT RADIO ADVERTISING SERVICES</h3>
  <a href="https://itac.org.za/wp-content/uploads/example2.pdf">Download</a>
</div>
</body></html>
"""

# Mirrors NCR's real structure: a <table> row where the link's own text
# ("Click to Download ZIP File") is useless, but the enclosing <tr> holds
# the reference number and title.
NCR_STYLE_HTML = """
<html><body>
<table>
<tr>
  <td>NCR1054112026 Terms of reference (TOR) - The appointment of a service provider for newspaper advertising placement</td>
  <td width="293"><a href="/phocadownload/2026/NCR1054112026.zip" title="NCR1054112026">Click to Download ZIP File</a></td>
</tr>
</table>
</body></html>
"""


def test_scrape_site_finds_title_several_levels_up_itac_style():
    soup = BeautifulSoup(ITAC_STYLE_HTML, "html.parser")

    def _fake_fetch(url):
        return soup

    import scrapers.base as base_module

    original = base_module.fetch_html
    base_module.fetch_html = _fake_fetch
    try:
        config = SiteConfig(
            source="itac-test",
            buyer_name="Test Entity",
            url="https://example.org/tenders/",
            link_matches=lambda href, text: href.endswith(".pdf"),
        )
        records = scrape_site(config)
    finally:
        base_module.fetch_html = original

    assert len(records) == 2
    titles = [r.description for r in records]
    assert any("ITAC 04-2025/2026" in t for t in titles)
    assert any("RADIO ADVERTISING" in t for t in titles)
    for record in records:
        assert record.buyer_name == "Test Entity"
        assert len(record.documents) == 1


def test_scrape_site_finds_title_in_grandparent_ncr_style():
    soup = BeautifulSoup(NCR_STYLE_HTML, "html.parser")

    def _fake_fetch(url):
        return soup

    import scrapers.base as base_module

    original = base_module.fetch_html
    base_module.fetch_html = _fake_fetch
    try:
        config = SiteConfig(
            source="ncr-test",
            buyer_name="National Credit Regulator (NCR)",
            url="https://example.org/tenders/",
            link_matches=lambda href, text: "phocadownload" in href,
        )
        records = scrape_site(config)
    finally:
        base_module.fetch_html = original

    assert len(records) == 1
    assert "newspaper advertising placement" in records[0].description
    assert "NCR1054112026" in records[0].description


def test_scrape_site_groups_multiple_documents_into_one_record():
    html = """
    <div>
      <p>GMA/099/26 PROVISION OF SOMETHING Tender Number: GMA/099/26
         Closing Date: 1 JANUARY 2027</p>
      <a href="/doc1.pdf">Tender Document</a>
      <a href="/doc2.pdf">Bidder List</a>
    </div>
    """
    soup = BeautifulSoup(html, "html.parser")

    def _fake_fetch(url):
        return soup

    import scrapers.base as base_module

    original = base_module.fetch_html
    base_module.fetch_html = _fake_fetch
    try:
        config = SiteConfig(
            source="group-test",
            buyer_name="Test Entity",
            url="https://example.org/",
            link_matches=lambda href, text: href.endswith(".pdf"),
        )
        records = scrape_site(config)
    finally:
        base_module.fetch_html = original

    assert len(records) == 1
    assert len(records[0].documents) == 2
    # Same known trailing-text behavior as above: the sibling links' text
    # gets swallowed since "Closing Date" is the last label in the block.
    assert records[0].closing_date.startswith("1 JANUARY 2027")
