# Data provider assessment (NVDA, AAPL, MBG.DE study)

Status: assessment only. **No provider has been subscribed to, no credential exists, and none is integrated.** The study
uses the sources listed in `research/sources/data_sources.yaml`; the only company price source is Yahoo Finance through the
unofficial `yfinance` library, which is `derived_only` (levels are never published, only returns and statistics).

How to read this page: facts marked **[checked 2026-12-20]** were read from search results for the provider's own or
third-party pages on that date; many came from third-party aggregators and are marked **[secondary]**. Anything marked
**[not checked]** is general background that was not verified here. Prices and limits change often: confirm on the
provider's site before relying on any figure. Redistribution rights are what matter most for this project because the
static site publishes derived data.

## What the project needs

| Need | Why |
|---|---|
| Daily adjusted closes for NVDA, AAPL, MBG.DE since at least 2010 | event studies and betas |
| Benchmarks: S&P 500, Nasdaq-100, equal-weight S&P 500, SOX, DAX, STOXX 600, auto sector | contamination checks |
| Corporate actions (splits, dividends, spin-offs) with a record | the Daimler Truck spin-off (2021-12-10) is in the history |
| Licence to publish derived statistics, ideally also levels | the public site |
| Intraday or timestamped quotes | assigning news to a session; currently not held |

## Candidates

| Provider | Coverage and depth | Frequency | Limits, cost | Redistribution / commercial use | Reliability notes | Verdict for this project |
|---|---|---|---|---|---|---|
| **Yahoo Finance via yfinance** (in use) | Equities, indices, ETFs worldwide; decades of daily history | Daily | Free; unofficial, can break without notice | Yahoo terms restrict redistribution; treated as `derived_only` | Adjusted closes unverified against a second source; spin-off adjustment unverified | Acceptable for a prototype only. Keep `derived_only`. |
| **Financial Modeling Prep** | US and global equities, fundamentals **[checked, secondary]**. Starter plan described as up to 5 years of US history **[secondary]** | Daily to intraday by plan | Free Basic 250 requests/day; monthly bandwidth caps by plan (500 MB Free, 20 GB Starter) **[checked]**; per-minute caps reported ~300 Starter **[secondary]** | Display and redistribution is described as an Enterprise arrangement **[checked]**; terms clauses for caching not read | HTTP 429 on exceeding limits **[secondary]** | Candidate if a licence for derived publication is confirmed with sales. Not integrated. |
| **EOD Historical Data (EODHD)** | 150,000+ tickers worldwide, 30+ years of EOD history on the All World plan **[checked]**. XETRA coverage **not confirmed** in results | EOD; intraday costs more calls | Free: 20 calls/day and 1 year of EOD **[checked]**. All World about USD 19.99/month with 100,000 calls/day and 1,000/minute **[checked]**. Bulk exchange request costs 100 calls | Not established in these results; read the terms before publishing any levels | Not assessed | Best price/depth candidate for EOD history; confirm XETRA and licence first. |
| **Polygon.io (now Massive)** | US equities; free tier 2 years, Starter 5 years, Developer 10 years, Advanced 20+ years **[secondary, conflicting]** | End-of-day to real time by plan | Free 5 calls/minute; Starter about USD 29/month **[secondary, prices conflict]** | Not established | Rebranded to Massive on 30 Oct 2025 **[secondary]**; plan details may have changed | US only: does not cover MBG.DE. Candidate for NVDA/AAPL and for intraday timestamps. |
| **Tiingo** | US equities and ETFs, IEX data, news **[checked]** | Daily and intraday | Free: 50 requests/hour, 1,000/day, 1 GB/month; Power about USD 30, Commercial about USD 50/month **[checked, secondary figures conflict]** | Free/Power: internal and personal use only; Commercial: internal commercial use; **redistribution always needs a separate licence** and attribution **[checked]** | Not assessed | US only. Good fit for NVDA/AAPL if a redistribution licence is obtained. |
| **Alpha Vantage** | Global equities; broad datasets | Daily to intraday | Free key: 25 requests/day (5/minute reported) **[checked]**; paid from about USD 49.99/month for 75/minute, tiers disagree between sources **[secondary]** | Terms page exists; not read here | Free tier too small for 3 stocks plus ~12 benchmarks refreshed daily with history | Not recommended as a primary source. |
| **Nasdaq (Data Link and Nasdaq.com)** | Not assessed | | | | | **[not checked]** |
| **Stooq** | Free daily history for many indices and stocks, including Xetra and indices | Daily | Free; no formal API | Terms unclear **[not checked]** | Unofficial; availability changes | Possible cross-check source for daily closes only. Not for publication. |
| **SEC EDGAR** | Filings (8-K, 10-K, 10-Q) for NVDA and AAPL; primary source for company disclosures | Event-driven, with acceptance timestamps | Free; limit of 10 requests/second per user; a descriptive User-Agent with contact is required **[checked]** | US government data; public | Authoritative | Use for primary-source event dates and filing timestamps (not integrated yet). Needs a contact in the User-Agent, which the project owner must supply. |
| **European disclosures** (Mercedes-Benz IR, BaFin, Deutsche Boerse ad hoc notices) | Ad hoc disclosures for MBG.DE | Event-driven | Free web pages; no standard API | Check each site's terms | Authoritative for company statements | **[not checked]** in detail. Candidate for timestamps on MBG.DE announcements. |
| **Central banks** (ECB, Fed H.15, Bank of England) | Policy rates and yields; already used | Daily | Free | Public; attribution | Reliable | In use (see data_sources.yaml). |
| **Eurostat** | HICP and macro series | Monthly | Free | Open licence **[not checked]** | Reliable | HICP already used through the ECB feed. |
| **FRED** | US macro and market series | Varies | API rate-limited; exact cap not confirmed on FRED's pages **[checked]** | **A 2024 terms update prohibits storing, caching or archiving FRED content and use for machine-learning training [checked, secondary quote]** | Reliable | **Do not add**: the project caches data. Fed H.15 is used directly instead. |

## Gaps this leaves

- **No licensed company price source.** Publishing levels is not allowed; derived statistics only.
- **No second source to check Yahoo's adjusted closes.** Stooq or EODHD would serve as an independent daily check.
- **No intraday timestamps.** Event assignment relies on documented times in news; `sessions.py` supports them when sources state a time.
- **No consensus estimates or options data.** "Surprise" is therefore not measured; events carry only qualitative expectation status.
- **No corporate-action feed.** The Daimler Truck spin-off adjustment is flagged but unverified.

## Recommended next step (decision for the owner)

1. Contact EODHD or Tiingo sales about a licence that covers publishing derived statistics (and levels, if wanted).
2. Add one independent daily source (EODHD or Stooq) to run the data-quality monitor's cross-check.
3. Add SEC EDGAR filing timestamps for NVDA and AAPL; this needs a contact string for the User-Agent that the owner chooses.

Until then every output stays labelled prototype-grade.

## Sources

Provider pages and search results consulted: Financial Modeling Prep pricing and plan pages; apis.io plan and rate-limit profiles; EODHD help (limits, plans) and pricing page; Polygon/Massive plan guides; Tiingo documentation and developer appendix; Alpha Vantage premium and API-key pages; SEC "Accessing EDGAR Data" and developer pages; FRED API terms of use.
