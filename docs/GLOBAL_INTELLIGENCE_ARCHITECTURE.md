# Architecture — Project Meridian (working name)

Status: **Phase 1 proposal, awaiting owner approval.** It builds on the existing FastAPI + SQLAlchemy/SQLite + Next.js 14 stack and adds no new framework.

---

## 1. Shape of the system: static-first

```
 ┌───────────────────────── ENGINE (Python, existing backend) ─────────────────────────┐
 │  ingest ──► normalise ──► cluster ──► classify ──► link to Themes                    │
 │  market data ──► event studies ──► factor betas ──► impact matrices                  │
 │  research/ (cases, themes, mechanisms, sources: reviewed files in Git)               │
 │  forecast models ──► registry snapshots (append-only, hash-chained)                  │
 │  resolver ──► scorer (Brier, log loss, calibration vs baselines)                     │
 │                         │                                                            │
 │              SQLite = rebuildable working cache, NOT the source of truth             │
 └─────────────────────────┬────────────────────────────────────────────────────────────┘
                           │ `python -m engine.publish` writes versioned JSON
                           ▼
                public-data/ (JSON snapshots + manifest.json with timestamps)
                           │
 ┌─────────────────────────▼──────────────────── SITE (Next.js static export) ──────────┐
 │  Reads JSON at build time (SEO, share previews) and at runtime (freshness check)     │
 │  Portfolio exposure computed entirely in the browser                                 │
 └───────────────────────────────────────────────────────────────────────────────────────┘

 Public:  GitHub Actions (daily cron) runs ENGINE → commits public-data/ → builds SITE → GitHub Pages
 Local:   bash start.sh runs FastAPI live, exactly as today (the frontend can read the live API or the JSON)
```

**Why static-first:** every computation is daily batch work; a public read-only site needs no server; GitHub Pages and Actions are free for public repositories; there is no database to expire, no cold starts and no attack surface. Moving to a real backend later (when there are user accounts or alerts) only means pointing the site at the FastAPI service, which keeps working the whole time.

**Sources of truth:**

| Data | Lives in | Why |
|---|---|---|
| Curated research (cases, themes, mechanisms, source register) | `research/**/*.yaml` in Git | Reviewable diffs, citations next to claims, full history |
| Forecast registry | `forecasts/registry/*.jsonl` in Git (append-only) | Public, tamper-evident record |
| Fetched data (news, prices, polls) | SQLite cache, rebuilt by jobs; published extracts in `public-data/` | Reproducible; raw third-party data is not redistributed |
| Secrets (optional Groq key) | `backend/.env` locally; GitHub Actions encrypted secrets | Never in Git or the frontend |

## 2. Module layout (adapting the existing backend)

```
backend/
  engine/                      NEW: batch entry points used by Actions and by the scheduler
    run_daily.py               orchestrates jobs (reuses services/jobs.py guards)
    publish.py                 writes public-data/*.json + manifest
  services/
    ingest/                    rss_ingestion.py (moved), official_releases.py, gdelt.py*
    events/                    clustering.py, classify.py (category, region, entities), significance.py
    themes/                    linker.py (story → theme rules), loader.py
    history/                   cases.py (load and validate YAML), matching.py, dates.py
    markets/                   series.py (provider interface), event_study.py (generalised historical.py),
                               factor_model.py (estimated betas), impact_matrix.py
    forecasting/               models/ (recession_probit.py, reference_class.py, presidential.py),
                               registry.py, resolver.py, scoring.py, baselines.py
    ai/                        provider.py (interface), groq.py, none.py (deterministic default)
    presidential.py, market_risk.py, ...   kept; France module
  routers/                     existing routers kept; new read-only routers mirror public-data/
research/
  mechanisms.yaml  attributes.yaml  sources/register.yaml
  cases/*.yaml     themes/*.yaml
forecasts/registry/YYYY.jsonl  forecasts/resolutions/YYYY.jsonl
public-data/                   generated; committed by Actions on a `data` branch (keeps main history clean)
```

(*) means to be evaluated in Phase 2 before adoption.

Moves are done with re-exports, so existing imports and the 55 tests keep working.

## 3. Data model

### 3.1 Database tables (SQLite cache, via SQLAlchemy; existing tables kept)

| Entity | Status | Key fields |
|---|---|---|
| `Source` | **extend** | + `kind` (official / publisher / aggregator / dataset), `licence`, `redistribution` (full / headline_link / derived_only / none), `attribution`, `register_id` |
| `Feed` | keep | as today, plus `region_default` |
| `Article` (NewsArticle) | **extend** | + `regions` (JSON), `category`, `cluster_id`, `is_official` |
| `Event` → used as **EconomicEvent** (story cluster) | **extend** | + `regions`, `category`, `significance`, `first_seen`, `event_date`, `publisher_count`, `theme_slugs`, `mechanism_tags`, `information_type` |
| `EconomicEntity` | new | name, type (country / central_bank / company / commodity / index), aliases, ISO codes |
| `MarketSeries` / `MarketObservation` | new | series_id, provider, unit, frequency; obs_date, value, fetched_at, `redistribution` |
| `DataFetchLog` | keep | already does what the brief asks |
| `PriceCache`, `DataCache`, `ProbabilitySnapshot`, `ProbabilityRevision` | keep | France module |
| `Forecast` (unused) | **retire**, replaced by the registry | |
| `ModelVersion` | new | model_id, semver, code commit, parameters hash, description |

Historical cases, themes, forecasts and resolutions are **loaded from files** into tables at the start of each run, so the database is fully rebuildable. This also means a migration framework is not needed yet. The ad-hoc `_migrate_db` is kept for the cache tables, and Alembic is adopted only when a persistent server database appears.

### 3.2 Historical case study (file schema, abridged)

```yaml
slug: roman-third-century-debasement
title: Debasement of the Roman silver coinage
period: { start: { year: 235, precision: decade, circa: true },
          end:   { year: 301, precision: year },
          display: "c. 235–301 CE" }
regions: [roman-empire]
mechanisms:   # from research/mechanisms.yaml
  - { id: currency_debasement, role: primary }
  - { id: war_finance, role: primary }
  - { id: price_controls, role: secondary }
attributes:   # from research/attributes.yaml
  monetary_regime: commodity_money
  monetary_sovereignty: full
  debt_market: none
sections:
  context:   { text: "...", evidence: medium, citations: [harl-1996, ...] }
  causes:    { ... }
  # ... all 18 fields from the brief
quantitative:            # only where sources exist; ranges allowed
  - { metric: "Silver content of the antoninianus", value_range: [..], unit: "%",
      as_of: "...", citation: "...", note: "Metallurgical estimates vary" }
lessons: [...]
limitations: [...]
reviewed: { by: owner, date: 2026-12-xx }
```

**Dates:** `year` is a signed integer using historical convention (−44 = 44 BCE; there is no year 0). `precision` is one of day / month / year / decade / century, and `circa` marks approximate dates. Modern dates may add ISO `date`. Sorting uses `(year, month or 0, day or 0)`. The display string is authored, never computed, so "late 3rd century" stays honest.

**Citations:** each `sections.*.citations` entry refers to `research/sources/register.yaml`, which holds the full reference, URL or DOI, access date and licence. A validation test fails if any claim section has no citation or cites an unknown source.

### 3.3 Forecast registry record (JSON Lines, one snapshot per line)

```json
{"forecast_id":"MER-2026-0001","snapshot":1,"created_at":"2026-12-20T07:00:00Z",
 "question":"Will the US enter a recession (NBER-dated) beginning before 2027-12-31?",
 "type":"binary","tier":"A","horizon":"12m","resolution_deadline":"2028-06-30",
 "resolution_criteria":"...", "resolution_source":"NBER Business Cycle Dating Committee",
 "probability":0.23, "previous_probability":null, "method_confidence":"medium",
 "model":{"id":"recession_probit","version":"1.0.0","commit":"abc123"},
 "inputs":{"spread_10y_3m":{"value":0.42,"as_of":"2026-12-19","source":"US Treasury"}},
 "drivers":[...], "evidence_for":[...], "evidence_against":[...], "assumptions":[...],
 "theme":"fed-easing-cycle", "analogues":["volcker-disinflation"],
 "prev_hash":"…", "hash":"sha256 of this line without the hash field"}
```

Rules enforced by `forecasting/registry.py` plus a CI test:
1. Lines are only appended. The test compares the registry against `origin/main` and fails on any changed or removed line.
2. `hash` and `prev_hash` form a per-forecast chain; a broken chain fails the build.
3. A new snapshot is written only if the probability moved by at least 1 point, inputs materially changed, or 7 days have passed. This keeps noise out of the record.
4. A resolution is a separate append-only record: `{forecast_id, outcome, resolved_at, source_url, resolver, notes}`. An ambiguous outcome is recorded as `annulled` with a reason; it is never dropped.

### 3.4 Scoring

- The score uses the **last snapshot before a cut-off**, and also a time-averaged score across all snapshots (so early forecasts are not hidden by late updates).
- Brier, log loss (with probabilities clipped to [0.01, 0.99] and documented), reliability bins (0–10%, …, 90–100%) with counts, and the Brier skill score versus each baseline.
- **Baselines:** base rate of the reference class, the uniform 50%, persistence ("no change" questions), and market-implied (Tier C) where available.
- Unit tests check every metric against hand-computed examples.

## 4. Intelligence pipeline (deterministic by default)

1. **Ingest:** official RSS and Atom feeds (central banks, statistics offices, treasuries), publisher RSS where terms allow headline+link, and optionally GDELT. Polite fetching: a user agent naming the project, conditional GET (ETag / Last-Modified), at most 1 request per feed per run, backoff on errors, and a `DataFetchLog` row per feed.
2. **Normalise:** the existing `normalize_entry`, plus URL validation (`https:` only) and HTML stripping.
3. **Cluster:** token shingles of normalised titles, Jaccard similarity ≥ threshold within 72 h, plus a shared-entity requirement. Pure Python, no new dependency. Tested on labelled pairs.
4. **Classify:** category (the 12 categories in the brief) and regions from keyword dictionaries and an entity gazetteer, extending the existing `apply_topic_tags`. Optional AI classification only fills gaps and is labelled.
5. **Significance:** a documented formula: `source_tier_weight × category_weight × log(1 + independent publishers) × official_bonus × theme_bonus × recency_decay`. Its components are shown in the research view.
6. **Theme linking:** declarative rules in each theme file (`match: {categories, regions, entities, keywords_any, keywords_none}`).
7. **Mechanism tagging:** inherited from the Theme. Stories without a Theme get none (no guessing).

**AI provider interface (`services/ai/provider.py`):** methods `summarise`, `classify` and `extract`, with implementations `none` (default, deterministic) and `groq` (existing code). All AI output is stored with provider, model, prompt version and timestamp (the `ai_analyses` table already has these fields), labelled "AI-generated" in the UI, and **never used as a probability input**.

## 5. Historical knowledge base and matching

### 5.1 Mechanism taxonomy (initial, about 30 tags in 6 families)
- **Monetary:** currency_debasement, money_supply_expansion, hyperinflation, monetary_reform, fixed_rate_break, monetary_tightening_shock
- **Fiscal / sovereign:** sovereign_default, debt_overhang, fiscal_dominance, war_finance, tax_base_erosion, austerity_shock, bond_market_revolt
- **Financial:** banking_panic, credit_bubble, asset_speculation, leverage_unwind, lender_of_last_resort, capital_flight
- **Real / supply:** energy_supply_shock, commodity_price_shock, trade_disruption, pandemic_shock, demographic_shock, technological_disruption
- **External / geopolitical:** sanctions_and_blockade, conflict_escalation, hegemonic_transition, tariff_escalation
- **Institutional:** price_controls, institutional_decline, central_bank_independence_shift

**Structural attributes** (used for differences): monetary_regime (commodity / convertible / fiat / currency_union / peg), monetary_sovereignty, debt_currency (domestic / foreign / mixed / none), creditor_base (domestic / foreign / official), exchange_regime, financial_depth, state_capacity (described qualitatively with citations).

### 5.2 Matching rule (transparent and testable)
For a Theme T and a case C:
- shared primary mechanisms = 2 points each; primary-to-secondary = 1; secondary-to-secondary = 0.5
- matching structural attributes = +0.5 each; a **critical mismatch** (for example a foreign-currency-debt case matched to a domestic-currency-debt theme on a debt mechanism) is flagged and caps the level at "Partial"
- Levels: **Strong** ≥ 5, **Partial** 2.5–5, **Weak** < 2.5 (thresholds documented and reviewed against curated expectations in tests)

Each match page is generated from data: shared mechanisms, matching attributes, critical differences, the case's short- and long-term outcome, evidence grade, and the standing caveat. An optional AI-written comparative paragraph is labelled and must cite only the two files' content.

### 5.3 MVP case-study candidates (to verify before inclusion)

| Era | Candidate | Main mechanisms | Starting sources to verify |
|---|---|---|---|
| Antiquity | Roman silver debasement and Diocletian's Price Edict (c. 235–301 CE) | debasement, war finance, price controls | Harl, *Coinage in the Roman Economy* (1996); Edict text; metallurgical studies |
| Medieval China | Song–Yuan paper money and its inflation (c. 1020s–1350s) | money expansion, war finance, monetary reform | von Glahn, *Fountain of Fortune* (1996) |
| Medieval Europe | Black Death: labour, wages, prices (1347–1350s+) | pandemic, demographic shock, price/wage controls | Broadberry et al. (2015); Bank of England Millennium dataset; Statute of Labourers 1351 |
| Early modern | Habsburg Spain's serial defaults (1557–1647) | sovereign default, war finance | Drelichman & Voth, *Lending to the Borrower from Hell* (2014) |
| Early modern | Dutch tulip episode (1636–37) | asset speculation (with the revisionist evidence that its macro impact was small) | Goldgar, *Tulipmania* (2007); Garber (1989) |
| 18th c. | Mississippi and South Sea bubbles (1719–20) | credit bubble, debt-for-equity, fiscal dominance | Neal (1990); Frehen, Goetzmann & Rouwenhorst (2013) |
| Revolutionary | French assignats (1789–96) | fiscal dominance, money expansion, hyperinflation | Sargent & Velde (1995); White (1995) |
| 19th c. | Overend, Gurney collapse and the Bagehot doctrine (1866) | banking panic, lender of last resort | Bank of England history; Bagehot, *Lombard Street* (1873) |
| Interwar | Great Depression (1929–33) | banking panic, fixed-rate break (gold standard), deflation | Friedman & Schwartz (1963); Eichengreen, *Golden Fetters* (1992) |
| 1970s | Oil shocks and stagflation; UK IMF loan (1973–82) | energy shock, inflation, monetary tightening | BoE, FRB and IMF archives |
| 1990s | Asian financial crisis (1997–98) | capital flight, peg break, foreign-currency debt | IMF evaluation reports |
| 2000s | Global Financial Crisis (2007–09) | credit bubble, leverage unwind, banking panic | US FCIC report (2011) |
| 2010s | Euro-area sovereign crisis (2010–12) | sovereign stress without monetary sovereignty | Lane (2012), *JEP* |
| 2020s | UK gilt / LDI crisis (Sep–Oct 2022) | bond market revolt, leverage unwind, central-bank backstop | Bank of England FSR and Bailey letter (Oct 2022) |
| 2020s | COVID-19 shock (2020–21) | pandemic, supply disruption, fiscal expansion | IMF WEO; official statistics |

That is 15 candidates. The MVP publishes the **12 that pass verification**, aiming for at least 3 before 1500 CE. Candidate datasets, each needing a licence check: Bank of England *A Millennium of Macroeconomic Data*; Maddison Project (CC BY 4.0); Jordà–Schularick–Taylor Macrohistory Database (**CC BY-NC-SA: non-commercial, so it cannot be used if the product becomes commercial**); Reinhart–Rogoff crisis data (terms unclear).

## 6. Markets: data providers and redistribution

A provider interface `markets/series.py` with `fetch(series_id, start, end) -> observations`, a per-provider rate limit, and a `redistribution` flag on every series. The publisher **refuses** to write raw values for series flagged `derived_only`; it writes only returns, percentiles and event-window statistics.

| Need | Preferred source | Redistribution (to verify) |
|---|---|---|
| EUR FX reference rates, euro-area yields | ECB Data Portal | Reuse with attribution |
| US Treasury yields | US Treasury | US-government data, generally public domain |
| UK gilt yields, Bank Rate | Bank of England database | BoE terms; to check |
| Brent / WTI | US EIA | US-government data, generally public domain |
| Macro (CPI, GDP, unemployment) | ONS (Open Government Licence), Eurostat, BLS/BEA, FRED (per-series terms), IMF, OECD, World Bank (CC BY 4.0) | Mostly open with attribution |
| Equity indices (S&P 500, FTSE 100, CAC 40, DAX, STOXX 600), gold | Yahoo via `yfinance` (existing) | **Restricted**, so `derived_only` on the public site |

## 7. Forecast models planned for the MVP

| Model | Tier | Method | Data | Backtest |
|---|---|---|---|---|
| `recession_probit` (US, 12 m) | A | Probit on the 10y–3m Treasury spread (published Estrella–Mishkin specification), refit in-repo | US Treasury yields, NBER dates | Out-of-sample since 1985; Brier score vs base rate |
| `presidential` (France 2027) | A | Existing Monte Carlo, plus **correlated bloc error and σ fitted on 2017/2022 polls** | Wikipedia poll tables | Backtest on 2017 and 2022 |
| `central_bank_next_decision` (Fed, ECB, BoE) | B | Reference class: decisions in comparable cycle phases; documented adjustments (latest guidance, last CPI vs target) | Official decision histories | Historical hit rate |
| `cpi_threshold` (UK, EA, US, next release) | B | Empirical distribution of month-on-month changes applied to the latest print | ONS, Eurostat, BLS | Rolling backtest |
| Geopolitical, sovereign-crisis and 5-year questions | D | Qualitative, with explicit reasons | n/a | n/a |

The existing 4-scenario France blend stays available in the research view as an *experimental signal composite*. It does **not** enter the registry.

## 8. £0 deployment assessment

Terms change, so everything below is re-verified before Phase 4 and recorded in `docs/DEPLOYMENT.md`.

| Option | Free? | Card needed | Sleep / cold start | Persistent storage | Commercial use | Verdict |
|---|---|---|---|---|---|---|
| **GitHub Pages + Actions** (public repo) | Yes; Actions minutes are free for public repos | No | None (static) | Git itself | Pages terms bar using it primarily for commercial transactions or SaaS. A free public research site is within normal use; revisit if monetised | **Recommended for the MVP** |
| Cloudflare Pages | Generous free tier | No | None | No (static) | Allowed | **Best fallback**, and the upgrade path if Pages terms become a concern |
| Vercel Hobby | Yes | No | Minimal | No | **Hobby is for non-commercial personal use** | Not suitable for a product with commercial intent |
| Render free web service + Postgres | Yes, with limits | No | **Sleeps after inactivity** (about 15 min) | Free Postgres **expires** after a fixed period | Allowed | Not suitable for a public record of forecasts |
| Fly.io | No longer a free tier for new accounts | Yes | n/a | n/a | n/a | Excluded |
| Hugging Face Spaces (CPU) | Yes | No | Sleeps | Ephemeral | Allowed | Not needed |

GitHub Actions gotchas to design for:
- Scheduled workflows can start late.
- They are **auto-disabled after 60 days without repository activity**. The daily data commits count as activity, and a health check alerts if the publish date is older than 48 h.
- The workflow token gets only `contents: write` on the data branch.
- Optional secrets (Groq) go in encrypted Actions secrets.

Freshness: `manifest.json` stores `generated_at` per dataset, and the site shows a "data as of" stamp plus a stale banner after 36 h.

## 9. Security and privacy

- Public mode has **no write endpoints**, because there is no server at all. The local FastAPI keeps `/api/portfolio/import`, but it is disabled when `PUBLIC_MODE=1`.
- Portfolio exposure is computed in the browser from the public impact-matrix JSON. Holdings never leave the device.
- The static site ships a strict Content Security Policy (`<meta http-equiv>`, since Pages cannot set headers): `default-src 'self'`, no third-party scripts, no analytics in the MVP (privacy-respecting analytics are an owner decision later).
- All external text is rendered as text (React escaping). Links are validated as `https:`. No HTML from feeds is ever injected.
- Pre-commit check (scripted): scan the staged diff for `ghp_|gsk_|sk-|AKIA`, `.env`, `*.db`, `rough_notes`.
- Every outbound data flow is listed in `research/sources/register.yaml` and on `/sources`.

## 10. Frontend changes

- `next.config.mjs`: `output: 'export'` in public builds, `basePath` for Pages, and the `rewrites()` block removed. `lib/api.ts` gains a `DATA_MODE` switch: `static` reads `/public-data/*.json`; `live` calls FastAPI (local development, unchanged).
- Dynamic routes (`/history/[slug]` and others) use `generateStaticParams` from the JSON lists, which gives real per-page HTML and Open Graph metadata. OG images are pre-rendered PNGs generated in the Actions build.
- Responsive navigation: top bar from 1024 px; bottom tab bar under 768 px. Tables become stacked cards under 640 px.
- Split `scenarios/page.tsx` while moving it under `/regions/france`.
- Add frontend tests for the critical display logic (probability formatting, staleness, label rendering) using the Node built-in test runner, so no new heavy dependency is added.

## 10b. Implemented extension: company coverage (NVDA, AAPL, MBG.DE)

The proposal above is now partly built. A company layer sits beside the macro engine: verified events with structured metadata
(`research/company_events.yaml`, `company_event_meta.yaml`), deterministic relevance and analogue scoring, event studies against less-contaminated
benchmarks, reference-class estimates computed on independent clusters, walk-forward validation with explicit promotion thresholds, a data-quality
monitor and a Big Cycle context panel. Everything is static JSON under `coverage/`. Not implemented: licensed company data, consensus or options
data, event timestamps, any validated company forecast (none is registered). See `docs/PHASE2_AUDIT.md` for the audit and `docs/NEWS_METHODOLOGY.md` for methods.

## 11. Architectural decisions (ADR summary)

| # | Decision | Alternative rejected | Reason |
|---|---|---|---|
| 1 | Static-first publishing | Always-on API server | £0, no persistence risk, simplest public site |
| 2 | Research content as reviewed YAML in Git | Content in SQLite | Citations, diffs and history; the DB stays rebuildable |
| 3 | Append-only, hash-chained JSONL forecast registry | DB table with an `updated_at` column | Public tamper-evidence |
| 4 | Themes as the analytic unit | Per-article LLM analysis | Credibility at £0 |
| 5 | Ordinal match levels | Similarity percentages | Avoids pseudo-precision until validated |
| 6 | Deterministic NLP by default, AI optional | LLM-first pipeline | Works without keys; reproducible |
| 7 | No Alembic yet | Adopt now | The DB is a cache; revisit when a server DB exists |
| 8 | Keep FastAPI and the scheduler for local use | Delete them | Preserves the owner's existing workflow and the future backend path |
