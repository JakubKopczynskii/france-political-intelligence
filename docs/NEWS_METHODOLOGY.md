# Methodology: news intelligence for NVIDIA, Apple and Mercedes-Benz

How a headline becomes a story page at `/coverage/story`, and where each number comes from. Companies covered: **NVDA, AAPL, MBG.DE**, nothing else.

**Rule of the system:** no language model decides relevance, similarity, probabilities or returns. Those are computed in code from sourced data. The only AI text is a one-line summary, always labelled. Code: `backend/meridian/coverage.py` (news side) and `backend/meridian/equity.py` (prices and statistics). Inputs: `research/companies/*.yaml`, `research/company_channels.yaml`, `research/company_events.yaml`, `research/company_scenarios.yaml`.

## 1. Pipeline

```mermaid
flowchart LR
    A[Official feeds<br/>Publisher RSS<br/>GDELT discovery] --> B[Collect and cluster<br/>existing Meridian engine]
    B --> C[Match transmission<br/>channels]
    C --> D{Relevant to<br/>NVDA, AAPL or MBG.DE?}
    D -- no --> X[Dropped]
    D -- yes --> E[Importance score]
    E --> F[Historical analogues]
    F --> G[Impact by horizon<br/>tiers B / C / D]
    G --> H[Scenarios and watch list]
    H --> I[Story page<br/>sections A to I]
    classDef drop fill:#3a1f1f,stroke:#a55,color:#fff
    class X drop
```

## 2. Collection

Reuses the existing Meridian news engine (`meridian/news.py`); there is no second one.

- **Official sources:** NVIDIA and Apple newsrooms, Federal Register (BIS export controls, USTR), European Commission press.
- **Publisher RSS:** BBC, CNBC, FT, Politico Europe, Al Jazeera, DW, France 24, NPR, MarketWatch. Only items under 3 days old and with an economic category are kept (max 12 per feed).
- **GDELT:** discovery only, with a company-specific query. It is rate-limited, so some runs get nothing from it. Reuters and AP headlines appear only this way.
- **Licensing:** for publishers, only the headline and link are published. Article snippets are used locally for analysis and removed before anything is written to `frontend/public/data/`.
- **Not used:** sources that refuse automated access (Guardian, Euronews, Les Echos, Commerce.gov) and anything behind a paywall. No scraping and no disguised user-agent.
- **Gap:** Mercedes-Benz has no newsroom feed reachable by script, so its news arrives through general publishers.

## 3. Transmission channels

`company_channels.yaml` defines 14 channels through which news can reach these companies, each with keywords: export controls, US–China trade, tariffs, Taiwan supply chain, AI capex, China demand, antitrust/regulation, EV policy, guidance/earnings, rates and valuation, FX, energy costs, consumer demand, corporate governance.

Keywords match **whole words** (case-insensitive), so "DMA" does not match inside "Madmax". Company names (NVIDIA/Nvidia/Jensen Huang, Apple/iPhone/Tim Cook, Mercedes-Benz/Mercedes/Daimler) are matched case-sensitively.

## 4. Company relevance (the filter)

A story is kept only if it is relevant to at least one of the three companies. A company is relevant when:

1. the story hits a channel that the company is **actually exposed to** (listed in its profile in `research/companies/<ticker>.yaml`), or
2. the company is named and the story has an economic category or a channel hit, or
3. two or more macro channels (rates, FX, energy, consumer demand) hit together. One macro word is never enough.

```mermaid
flowchart TD
    S[Story text and categories] --> M[Match channels<br/>whole words]
    M --> E{Channel the company<br/>is exposed to?}
    E -- no --> N{Company named AND<br/>economic category or channel hit?}
    N -- no --> Q{Two or more<br/>macro channels?}
    Q -- no --> DROP[Not relevant]
    Q -- yes --> KEEP
    N -- yes --> KEEP
    E -- yes --> G{Generic channel<br/>earnings or governance?}
    G -- yes --> GM{Company named?}
    GM -- no --> DROP
    GM -- yes --> KEEP
    G -- no --> B{Broad trade channel<br/>tariffs or US-China?}
    B -- no --> KEEP
    B -- yes --> BM{Company named, or product<br/>or sweeping term present?}
    BM -- no --> DROP
    BM -- yes --> KEEP
    KEEP[Relevant: score and reasons recorded]
```

Guards against false positives:

- **Generic words need the company named:** guidance/earnings and corporate-governance channels count only if the company is mentioned in the text.
- **Broad trade stories must be material:** a tariff or US–China trade story that does not name the company needs a product term for that company (for example chips for NVDA, smartphones for Apple, cars or steel for Mercedes) or a sweeping term (reciprocal tariffs, all imports, Section 232). A tariff notice on sugar is therefore dropped.
- **Relevance score:** 0.45 if the company is named, plus 0.55 × the strongest channel weight, plus 0.1 per extra channel, capped at 1. Channel weight = kind weight (policy, geopolitical, earnings 1.0; regulation, corporate 0.9; demand 0.8; macro 0.5) × exposure confidence (high 1.0, medium 0.85, low 0.6).
- Every match records its reason in plain text, shown on the story page.

## 5. Company exposure profiles

Each company profile lists exposures: channel, mechanism, direction hint, confidence, evidence with source and date, evidence against, and what is missing. Evidence carries a status: `verified_primary` (company filing or release), `verified_secondary` (reputable reporting), `to_verify` (no confirming source). Examples of sourced figures: NVIDIA China revenue about 9% of FY2026 revenue; Apple Greater China about 17% and iPhone about 53%; Mercedes Cars China about 31% of units in 2025.

Some figures came from search summaries of filings rather than the filings themselves, and are marked as such. Profiles are AI-assisted drafts awaiting human review.

## 6. Importance score (0–100)

A transparent weighted sum; every part is shown on the page.

| Part | Weight | How it is set |
|---|---|---|
| Source credibility | 0.20 | 1.0 official release, 0.8 publisher |
| Company exposure | 0.25 | strongest company relevance score |
| Market sensitivity | 0.20 | policy/geopolitical/earnings channels weigh most, macro least |
| Economic significance | 0.15 | weight of the strongest economic category |
| Novelty | 0.10 | exp(−hours since publication / 48) |
| Geographic reach | 0.05 | 1.0 if two or more regions tagged, else 0.5 |
| Breadth | 0.05 | 0.4 + 0.2 per publisher reporting the same event (cap 1) |

```mermaid
pie showData title Importance score weights
    "Company exposure" : 25
    "Source credibility" : 20
    "Market sensitivity" : 20
    "Economic significance" : 15
    "Novelty" : 10
    "Geographic reach" : 5
    "Breadth" : 5
```

**Not assessed, and said so on every page:** surprise versus expectations and whether the news was already priced in. Both need consensus or options data that Meridian does not have. Importance is a ranking aid, not a measure of price impact.

**Verification status:** "official release", "single publisher report", or reported by several publishers (clustered by the existing engine). It is not independent fact-checking.

## 7. Historical analogues

The library (`company_events.yaml`) holds **16 verified events**, each confirmed by at least two sources. Only date, timing and facts are recorded; **stock reactions are always computed from prices, never typed**. Each event lists context, confounders and limits.

```mermaid
flowchart LR
    S[Current story<br/>channels, company, kind, regime] --> SH{Shares at least<br/>one channel?}
    SH -- no --> OUT[Not shown]
    SH -- yes --> SC[Score = 0.5 channels<br/>+ 0.2 company + 0.1 kind<br/>+ 0.2 market regime]
    SC --> T{Score}
    T -- "0.65 or more" --> ST[Strong]
    T -- "0.50 to 0.65" --> MO[Moderate]
    T -- "0.35 to 0.50" --> WK[Weak]
    T -- "below 0.35" --> OUT
```

Similarity of a past event to a current story:

```
score = 0.5 × channel overlap (Jaccard)
      + 0.2 × company match   (same company and direct role 1.0; same company 0.6; other company 0.3)
      + 0.1 × same kind of event
      + 0.2 × market-regime similarity (US 10-year yield, VIX)
```

A precedent needs at least one shared channel. Labels: **strong** ≥ 0.65, **moderate** ≥ 0.50, **weak** ≥ 0.35; below that it is not shown. Up to three events per story, one per event. Each precedent lists similarities, differences (including different market conditions), and why the comparison could fail (confounders and limits from the event record). When no event qualifies, the page says "no reliable precedent". A strong label means structurally similar, not that the outcome will repeat. Channel overlap can be generous (a political story about export-controlled chips can match an AI sell-off through the AI-spending channel), so read the shared channels and differences before relying on a "strong" label.

## 8. Event studies (what the stock actually did)

Data: Yahoo Finance adjusted closes (split- and dividend-adjusted) in local currency. Yahoo is unofficial, so series are marked `derived_only`: **only returns and paths indexed to 100 are published, never price levels.**

```mermaid
flowchart TD
    N[News with date and timing] --> T{Event date is a<br/>trading day?}
    T -- no --> NX[Next trading day]
    T -- yes --> TM{Timing}
    TM -- "pre-market or intraday" --> D0[Event day = that date]
    TM -- after close --> NX
    D0 --> BASE[Base = previous close]
    NX --> BASE
    BASE --> W[Windows: day 0, +1, +2, +3, +5 trading days<br/>7, 14, 30, 60, 90, 180, 365 calendar days]
    W --> R[Raw, excess and abnormal return<br/>abnormal = stock minus beta x benchmark]
    B250[Beta from 250 trading days<br/>ending 10 days before base] --> R
```

- **Event day** = the first trading day on which the news was tradable. After-close news moves to the next trading day only if the event date is a trading day; weekends and holidays roll forward. **Base** = the previous close.
- **Windows:** event day, +1, +2, +3, +5 trading days; 7, 14, 30, 60, 90, 180, 365 calendar days. A window the data does not cover is shown as missing, never filled.
- **Benchmarks:** NVDA vs S&P 500 (sector: semiconductor index, also NASDAQ-100); AAPL vs S&P 500 (sector: NASDAQ-100); MBG.DE vs DAX (sector: European autos ETF, also STOXX 600).
- **Three returns per window:** raw stock return, excess return (stock minus benchmark), and **abnormal return** (stock − β × benchmark). β comes from OLS on the 250 trading days ending 10 days before the base, so no information from the event leaks into the estimate.
- Also computed: volatility before and after, maximum drawdown and run-up over 90 days, and recovery time.
- Data flags mark windows crossing corporate actions such as the 2021 Daimler Truck spin-off (checked: no discontinuity). The 2026-11-23 NVDA +31.5% move was checked against several reports and is real.
- The S&P 500 contains NVDA and AAPL, which slightly understates their abnormal moves.

## 9. Impact by horizon and tier

Twelve horizons: next day, 2, 3, 5 trading days; 7, 14, 30, 60, 90, 180, 270, 365 calendar days. The direction of news cannot be read reliably from a headline, so **both** "bad for the company" and "good for the company" are computed and the reader chooses.

```mermaid
flowchart TD
    H{Horizon} -- "180 to 365 days" --> C1[Tier C only<br/>normal range of the stock]
    H -- "next day to 90 days" --> OWN{8 or more independent events<br/>for this company and channel?}
    OWN -- yes --> B1[Tier B, own history]
    OWN -- no --> POOL{8 or more across<br/>all three companies?}
    POOL -- yes --> B2[Tier B, pooled]
    POOL -- no --> D1[Tier D<br/>history only, no forecast]
    B1 --> BAY[Bayesian update of abnormal return<br/>with 0.5x and 2x prior sensitivity]
    B2 --> BAY
    A[Tier A] -.-> NEVER[Never awarded]
```

| Tier | Meaning | Awarded when |
|---|---|---|
| **A** | validated out of sample | never; no model qualifies |
| **B** | reference-class estimate | at least 8 independent (distinct) events in the company's own or the pooled three-company class, short and medium horizons |
| **C** | unconditional baseline: how the stock normally moves | always at 180–365 days; shown alongside everything else |
| **D** | descriptive history only, no forecast | otherwise |

- **Reference class:** past observations with the same direction and a shared channel (pooled across companies and restricted to the same kind of event).
- **Tier B estimate:** a Bayesian update of abnormal return. Prior: no effect, with spread equal to the normal "no-drift" spread at that horizon. Each past event is one noisy observation. Results are shown with a 0.5× and 2× prior-spread sensitivity. Expected total return = abnormal + β × the benchmark's unconditional median.
- **Tier C baseline:** block bootstrap (10-day blocks, last 1,250 trading days, 20,000 simulations, fixed seed) giving the 5th to 95th percentile range, median, chance of a rise and expected shortfall. The abnormal range removes each stock's five-year drift. It says nothing about any particular news.
- **Today:** with 16 events almost no class reaches 8 independent events, so nearly every panel is Tier D history plus the Tier C range. That is deliberate.
- **Observed since publication:** a separate box shows what the stock and its benchmark have done since the story was published, to the latest close. It includes everything else that moved the stock and is not the effect of the story.

## 10. Factor models (company pages, experimental)

Regression of each stock on company-specific factors over non-overlapping 20-trading-day windows: NVDA on S&P 500, semiconductors, US 10-year, VIX; AAPL on NASDAQ-100, US 10-year, USD/CNY, VIX; MBG.DE on DAX, European autos, EUR/USD, USD/CNY, euro 10-year, Brent. Reported with R², 90% intervals and a split-half stability check (sign stable or not). Collinearity matters: for example the autos ETF absorbs the market for Mercedes, so the DAX coefficient is unstable. This is explanatory, not a forecast.

## 11. Validation

```mermaid
flowchart LR
    M1[Baseline model] --> W1[Walk-forward, monthly origins since 2012]
    W1 --> K1[Interval coverage, pinball loss,<br/>error vs zero-return and historical mean]
    M2[Reference-class model] --> W2[Predict each event only from earlier<br/>same-kind events ended 370+ days before<br/>4 predictions per horizon]
    W2 --> V2[Verdict: insufficient sample]
    K1 --> P[Validation page]
    V2 --> P
```

On `/coverage/validation`:

- **Baseline walk-forward backtest:** forecasts made monthly since 2012, scored on interval coverage, pinball loss and error against a zero-return guess and a historical mean. It beats zero-return nearly everywhere. Coverage is about 87–97% for a 90% interval on AAPL and MBG.DE, but **NVDA under-covers at long horizons** (about 81% at 180 days, 70% at 365).
- **Reference-class backtest:** only 4 predictions per horizon, so the verdict is **"insufficient sample"**. No claim of skill is made.
- Nothing is registered in the append-only forecast registry, so there is no live track record yet.

## 12. Scenarios

`company_scenarios.yaml` holds qualitative templates per channel: first-, second- and third-order effects, and Upside / Central / Downside / Tail scenarios each with trigger, what would confirm it, what would rule it out, and a timeframe. Each is marked **conditional** (depends on a decision not yet taken) or **speculative**. **There are no probabilities and no price targets.** The implication line cites computed numbers from the event library. These are AI-assisted drafts for review.

## 13. Pictures

Stories carry an **illustration**, never a photo of the event. `research/coverage_media.yaml` maps each transmission channel (and each company) to one openly licensed picture from Wikimedia Commons, with author, licence and a link to the file page, as reported by the Commons API. A story uses the picture of its first matched channel that has one, otherwise the company picture. Channels with no suitable open picture (governance, energy costs, consumer demand, Taiwan) fall back to the company picture.

- Each picture is captioned "Illustration: …" with credit and licence; the main page lists all credits.
- Publisher photographs are not used: their licences do not allow redistribution, and the feeds are used for headline and link only.
- A test checks every entry has an open licence, a credit and a Commons file page.

## 14. Known limits

- 16 events and 19 company observations: small samples, no Tier A.
- Relevance and similarity are rule-based, so wording outside the keyword lists is missed and loose wording can still match.
- Exposure profiles are partly based on search summaries of filings; `to_verify` items remain.
- No consensus, options or intraday data, so surprise and priced-in are not measured.
- No verified earnings calendar; the pages link to official sources instead.
- Yahoo prices are unofficial; a licensed vendor would be needed for anything beyond a prototype.
- The one-line AI summary comes from a small local model and can mix up unrelated lines in a feed.
- Ray Dalio Big Cycle context and the daily email are not implemented (the email is architecture-only in `COMPANY_INTELLIGENCE_AUDIT.md`).

Research and educational tool, not investment advice.

---

## 15. Phase 2 updates (2026-12-20)

These supersede the earlier text where they differ. Full audit: `docs/PHASE2_AUDIT.md`.

- **Events**: 43 verified events (each with at least two sources) and structured metadata. Unverified candidates are kept apart and never used.
- **Independence**: observations are grouped into clusters (same event; same development within 30 days; any events within 7 days). Tiers, Bayesian updates and bootstrap intervals use clusters; pages show raw and effective counts. Pooling across companies is limited to tariffs, US-China trade, China demand and rates.
- **Analogues**: score = weighted sum over mechanism, exposure, macro, regime, political setting and size, with company-specific weights (NVDA 35/15/10/10/20/10, AAPL 35/20/10/15/10/10, MBG.DE 30/15/15/15/15/10 per cent in that order). Missing dimensions are dropped and weights renormalised. Each match lists supporting and contradicting evidence and its rank under three alternative weightings. Strong needs a shared primary mechanism, usable price data, evidence quality A or B and rank stability. It is a heuristic index, not a probability.
- **Market regime** is company-specific and point-in-time: NVDA and AAPL use US yields (10-year, 2-year), VIX, Nasdaq-100, S&P 500 and semiconductors; MBG.DE uses Bund and euro-area yields, DAX, STOXX 600, European autos, EUR/USD and Brent.
- **Windows**: event day, +1, +2, +3, +5, +10, +30 trading days and calendar windows to 365 days; plus the previous session and previous five sessions to reveal anticipation. Windows are compared in `validation.json.window_sensitivity`.
- **Benchmarks**: each company file documents which benchmarks contain the stock. Abnormal returns are available against the primary, sector and less-contaminated benchmarks (equal-weight S&P 500 ETF; STOXX 600); `benchmark_sensitivity` shows how much the choice moves the result. Currency: NVDA and AAPL in USD against USD benchmarks; MBG.DE in EUR against EUR benchmarks. Prices are provider-adjusted closes (corporate-action adjustment unverified; the Daimler Truck spin-off is flagged).
- **Sessions**: `sessions.py` maps a documented timestamp to the first tradable session (NASDAQ 09:30-16:00 New York; Xetra 09:00-17:30 Berlin). No event has a documented timestamp yet, so labels are used and marked `assumed`.
- **Validation**: strict walk-forward test with MAE, RMSE, volatility-scaled error, directional accuracy, Brier score, log loss, calibration bands and interval coverage, against zero-return, market-drift and historical-mean baselines, split by company, horizon, category, mechanism and model. A model is promoted only if all `PROMOTION` thresholds pass (at least 30 predictions from at least 20 clusters, beats the best baseline in both halves, directional lower bound above 0.5, coverage 80-97%, calibration gap at most 0.15). None passes.
- **Data quality**: `coverage/data_quality.json` with the time of the last update.
- **Big Cycle**: a context panel (short-term cycle, long-term debt, internal order, external order, monetary order): measured values from held series, separate interpretation, no score, shown on a story only for linked channels.
