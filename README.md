# tender-alert-bot

Emails you when a new (or changed) tender/RFQ/bid matching your keywords
appears on South Africa's National Treasury eTenders portal **or** on one
of 8 government/SOE sites that run their own separate tender page outside
that central system (see "External site scrapers" below).

Keywords out of the box: `newspaper`, `advertising`, `print media`, `media buy`, `media agency`, `radio station`, `radio slots`, `billboard`.
(Deliberately excludes `advertisement` -- South African government tenders use
"re-advertisement" as boilerplate for reopening any unrelated bid, so that
word alone floods matches with irrelevant tenders.)

## How it works

For the central system, this uses National Treasury's own **public OCDS
API** (Open Contracting Data Standard) rather than scraping the public
website's HTML (fragile — breaks every time the site is redesigned). It
publishes every tender as structured JSON:

- API: `https://ocds-api.etenders.gov.za/api/OCDSReleases`
- Docs / interactive schema: `https://ocds-api.etenders.gov.za/swagger/index.html`
- No API key needed.

Each run:

1. **Fetch** every release published in the last `LOOKBACK_DAYS` days (default 30 —
   wide enough to catch amendments to tenders that were published earlier).
2. **Filter** to releases whose tender title or description contains one of
   your keywords.
3. **Diff** each match against a small SQLite database (`data/seen_tenders.db`)
   of everything we've already alerted on. A tender is flagged as:
   - **NEW** — first time we've seen this OCID.
   - **CLOSING DATE CHANGED** — same OCID, closing date differs from last run.
   - **ERRATUM / AMENDMENT** — same OCID, an amendment was added (this feed
     has never populated amendments in practice -- see note below).
   - **NEW DOCUMENT ADDED** — same OCID, a document was added to the tender
     that wasn't there last time. This feed doesn't carry structured
     award/outcome/cancellation/status data at all (confirmed against live
     tenders closed over a month ago: `awards`, `contracts`, and `status`
     are always empty) -- a newly-added document is the only signal we have
     that something happened. It could be an award notice, a cancellation,
     an addendum, or just a clarification; the email flags it and links the
     document so you can check.
   - **UPDATED** — same OCID, something else in the tracked fields changed.
4. **Email** one alert per new/changed tender via Gmail SMTP, containing:
   description, organ of state (buyer), date published, closing date,
   compulsory briefing info, document links, and any amendment history.

   Briefing info specifically: this feed never carries a structured
   "milestones" field (confirmed against live data), so `pdf_scan.py`
   downloads the tender's PDF document(s) and searches the extracted text
   for a briefing/site-meeting mention, pulling out the surrounding
   sentence (confirmed working against a real tender: it correctly found
   "A Compulsory briefing session meeting will be held on 23 November
   2026 at ... Ga-Phahla Community Hall, commencing at 10H30 to 11H00").
   Deliberately does NOT search on the word "compulsory" alone -- that
   appears constantly in unrelated boilerplate ("COMPULSORY BID
   DOCUMENTS", etc.) and floods the match with noise. If nothing is
   found (scanned-image PDF with no text layer, a download failure, or
   the briefing just isn't mentioned in the document), the email says so
   honestly rather than claiming there is no briefing.

**What this feed does *not* provide, confirmed by direct testing against
live data:** award status (who won), a bid register (who applied), or a
cancellation flag. The OCDS schema supports all of these, but National
Treasury's implementation leaves them empty even for tenders closed well
over a month ago. The "new document added" alert above is the closest
practical substitute.

> **Important — verify the schema on your first real run.** The sandbox this
> project was built in could not reach `etenders.gov.za` (network egress was
> blocked), so `parser.py` was written defensively against the published
> OCDS standard, with fallback field names where the standard allows
> variation — but it hasn't been run against a live response. Before you
> trust it, run:
> ```
> python inspect_api.py
> ```
> This fetches one real page and prints both the raw JSON and what the
> parser extracted from it. If a field looks wrong or empty, fix the
> corresponding line in `parser.py` (each extraction is a small, isolated
> `.get(...)` chain — safe to tweak).

## Setup

### 1. Install

```bash
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Create a Gmail App Password

Alerts send FROM a Gmail account you control, using an **App Password**
(not your normal Gmail password — Google blocks plain-password SMTP login).

1. Turn on 2-Step Verification: https://myaccount.google.com/signinoptions/two-step-verification
2. Create an app password: https://myaccount.google.com/apppasswords
3. Copy the 16-character password it gives you.

### 3. Configure

```bash
cp .env.example .env
```

Edit `.env`:
- `GMAIL_ADDRESS` — the Gmail account you just made an app password for.
- `GMAIL_APP_PASSWORD` — that 16-character app password.
- `ALERT_RECIPIENTS` — comma-separated addresses to send TO (can be the same Gmail address, or any inbox).
- `KEYWORDS` — comma-separated, edit freely.
- `LOOKBACK_DAYS` — how far back to re-scan each run.

### 4. Verify the API schema, then do a first run

```bash
python inspect_api.py   # confirm field names look right (see note above)
python main.py           # real run — will email you for every current match
```

The first run will likely email you every currently-open tender that
matches your keywords (everything is "new" the first time). That's
expected — after that, you'll only get alerts for genuinely new or changed
tenders.

## Running it on a schedule (free, no server) — GitHub Actions

1. Push this project to your own new GitHub repository.
2. In the repo's **Settings → Secrets and variables → Actions**, add:
   - **Secrets**: `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`, `ALERT_RECIPIENTS`
   - **Variables** (optional, has defaults): `KEYWORDS`, `LOOKBACK_DAYS`
3. That's it — `.github/workflows/scrape.yml` runs every 3 hours
   (`workflow_dispatch` also lets you trigger it manually from the Actions
   tab), and commits the updated `data/seen_tenders.db` back to the repo
   after each run so state persists between runs.

To change the schedule, edit the `cron:` line in `.github/workflows/scrape.yml`
(it's in UTC — South Africa is UTC+2).

## Running it on a schedule — your own machine/server instead

If you'd rather not use GitHub Actions:

- **Linux/macOS**: add a cron entry, e.g. `0 */3 * * * cd /path/to/tender-alert-bot && .venv/bin/python main.py`
- **Windows**: use Task Scheduler to run `python main.py` on an interval.
- **Any always-on box**: a simple `while true; do python main.py; sleep 10800; done` works too, just keep it running (e.g. in `tmux`/`screen`, or as a systemd service).

## External site scrapers

National Treasury's central eTenders portal doesn't carry every tender in
South Africa -- some national/provincial public entities run their own
separate tender page instead. `main.py` queries the OCDS feed **and** every
scraper in `scrapers/`, merging results before keyword matching, so
everything downstream (dedup, the "new document added" check, the PDF
briefing scan, the email) works identically regardless of source.

Confirmed working (plain HTTP GET, no login wall, no JavaScript rendering)
and currently scraped:

- ITAC (`itac.org.za`), Gautrain Management Agency, SAHRA, SABC, National
  Gambling Board, HSRC, NCR -- all static HTML, parsed by walking up from
  each tender's document link to the nearest ancestor that actually adds
  context (see `scrapers/base.py` -- deliberately not "take the longest
  text in range", which was tested and found to merge sibling tenders
  together once it over-walked to a shared ancestor).
- Land Bank -- the page itself requires JavaScript (confirmed: the raw HTML
  literally says so), so this tries the underlying SharePoint list's REST
  API directly instead, using a list ID found in the page source. This is
  a genuine long shot (many SharePoint deployments block anonymous REST
  access even on an otherwise-public page) -- if it stops returning
  anything, that's expected, not a bug to chase.

Investigated and deliberately NOT included, with the reason:

- **SANRAL, Telkom** -- actual tender publication is behind a login wall
  (confirmed: fetching the tenders page redirects straight to a login
  screen / the public page is policy text only).
- **RTMC, IRBA** -- blocked outright (`HTTP 403`, bot/WAF protection).
- **Coega** -- confirmed JavaScript-only SPA shell ("Loading Coega site...");
  would need a headless browser (e.g. Playwright), a meaningfully bigger
  lift than the sites above.
- **PIC, Compensation Fund, UIF, SAA, SAPO, Armscor, PPRA, NERSA** -- no
  public tenders page could be found at all.
- **FIC** -- no separate page found, but its notices appear to already flow
  through the central eTenders system, so nothing is likely missing.
- **EDI Holdings** -- this entity was wound up around 2011 and no longer
  exists.

Adding a new site later: confirm with a plain `curl`/`requests.get` first
(a 403, a login redirect, or a "please enable JavaScript" message in the
response body means it doesn't belong here) before writing a
`scrapers/<name>.py` -- most sites just need a `SiteConfig` with a
`link_matches` predicate; `scrapers/base.py`'s generic engine handles the
rest. `extract_labeled_field` additionally picks up explicit "Label:
value" text when a site spells out fields plainly (Gautrain's "Compulsory
Briefing Session:" is the current example).

## Project layout

```
config.py        settings loaded from .env / environment
ocds_client.py   talks to the OCDS API (pagination, retries)
parser.py        raw OCDS release -> flat TenderRecord
filters.py       keyword matching
storage.py       SQLite "have we alerted on this before?" memory
pdf_scan.py      best-effort briefing/site-meeting extraction from tender PDFs
scrapers/        external (non-OCDS) tender site scrapers -- see above
notifier.py      builds + sends the email
main.py          wires it all together — this is what you run/schedule
inspect_api.py   one-off helper to sanity-check the live API schema
debug_search.py        one-off: search the raw feed by name/term, bypassing KEYWORDS
debug_awards.py        one-off: checks whether the feed carries award/status data
debug_release_lookup.py one-off: look up specific ocid(s) directly (fast, no pagination)
debug_pdf_scan.py      one-off: check what text pypdf can extract from a tender PDF
.github/workflows/debug.yml  runs any debug_*.py manually from the Actions tab
tests/           unit tests using a synthetic OCDS fixture (no network needed)
```

## Extending it later

- **More organs of state / provinces**: the OCDS feed already covers all
  national + provincial tenders; just broaden `KEYWORDS`.
- **HTML email formatting**: `notifier.py`'s `build_body` returns plain
  text on purpose (simplest possible starting point) — swap in an HTML
  `MIMEText` part if you want richer formatting/links.
- **Slack/SMS instead of (or alongside) email**: `main.py` only calls
  `send_email` in one place — easy to add another notifier function next
  to it (e.g. Twilio for SMS, a Slack webhook).
- **Multiple keyword profiles per recipient**: currently one keyword list
  for everyone in `ALERT_RECIPIENTS`; if you need per-person keyword sets,
  that's a small change to `config.py` + a loop in `main.py`.
