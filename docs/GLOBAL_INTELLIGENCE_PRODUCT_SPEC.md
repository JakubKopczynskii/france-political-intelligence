# Product Specification — Project Meridian (working name)

Status: **Phase 1 proposal, awaiting owner approval.** Companion documents: `GLOBAL_INTELLIGENCE_AUDIT.md` (what exists), `GLOBAL_INTELLIGENCE_ARCHITECTURE.md` (how it is built), `GLOBAL_INTELLIGENCE_ROADMAP.md` (in what order).

*Understand the past. Interpret the present. Anticipate the future.*

---

## 1. The product in one paragraph

A free, public, no-login research site that takes the economic developments that matter this week, explains them in plain language, shows where similar *mechanisms* have played out before (from the third-century Roman Empire to 2022 UK gilts), lays out what could happen next and what it would mean for markets, and keeps a permanent, public, scored record of every probability it publishes. The scored record is the moat. Anyone can write commentary; very few publish a forecast ledger they cannot edit.

## 2. Design principles (in priority order)

1. **Credibility over coverage.** Ten well-sourced case studies beat a thousand thin ones. Six defensible forecasts beat sixty invented ones.
2. **Every number has a label.** It is one of: *observed data*, *historical evidence*, *model output*, *analyst assumption*, *AI-generated text* or *scenario*. These six labels are shown in the UI (the codebase already has an `InfoTypeLabel` component for this).
3. **No number without a method.** If a probability cannot be justified, the platform shows a qualitative assessment and says why.
4. **Nothing is silently changed.** Forecasts are append-only, and published research pages carry a revision history.
5. **£0 to run.** Nothing in the MVP requires payment, a card on file or an API key.

## 3. Audiences and progressive disclosure

One interface. Every analysis page has three layers, shown as stacked sections on mobile and tabs on desktop:

| Layer | For | Contains |
|---|---|---|
| **At a glance** | General public | 3–5 sentences in everyday language: what happened, why it matters, what to watch. No jargon, no unexplained numbers. |
| **Investor view** | Retail investors | Affected markets and direction, transmission mechanism, historical market reactions, scenario table. |
| **Research view** | Professionals | Data series with timestamps, model assumptions, method, confidence and data-quality notes, full source list, model disagreement, downloadable JSON. |

## 4. Geographic scope (honest coverage)

| Tier | Regions | What "covered" means in the MVP |
|---|---|---|
| Core | UK, Euro area (with France as a deep module), US, China | Curated themes, market benchmarks, official-source news, forecasts where methods exist |
| Monitored | Japan, India, Middle East, emerging markets, Latin America, Africa | News is tagged by region when it appears in core feeds; no dedicated data or forecasts |

The site shows a coverage badge on each region and **never claims global coverage**. China is the weakest core region for free, redistributable, timely data. The MVP will say so and lean on IMF, World Bank and BIS series, plus clearly attributed official releases.

## 5. Core concept: Themes

A single news article cannot carry a credible "why it matters / history / scenarios / market impact" analysis without either a paid LLM or a human. Generating that per article with a free LLM would produce exactly the unsupported AI narrative the brief forbids.

So the analytic unit is the **Theme**: a persistent, curated research dossier on a live economic situation, for example:

- *UK fiscal credibility and gilt yields*
- *Euro-area sovereign spreads and French politics* (absorbs the existing France/CAC 40 work)
- *US tariff escalation*
- *Fed easing cycle and US inflation*
- *China property, deflation and credit*
- *Middle East conflict and oil supply*

Each Theme carries: a plain-language explanation, the causal mechanisms at work (from a fixed taxonomy), historical matches, bull/base/bear scenarios, market transmission, linked forecasts and indicators to monitor. Themes are written and reviewed as research. The text may be AI-assisted, and is labelled as such with a "last reviewed" date.

News stories are **attached to Themes automatically** by deterministic rules (category, region, entities, keywords). A story inherits its Theme's analysis ("This story is part of: UK fiscal credibility → see history, scenarios, forecasts"). A story that matches no Theme still appears with its factual metadata and source link, plus a "not yet analysed" label. Over time, recurring unmatched stories reveal which new Themes are needed.

This is the vertical slice the brief asks for: **story → theme → mechanisms → historical cases → scenarios → market impact → forecasts → registry → resolution → scoring.**

## 6. The six product areas

### A. Today's Intelligence
- **Sources:** official releases first (central banks, statistics agencies, finance ministries), then publisher RSS feeds whose terms permit headline-and-link display, plus the GDELT event database for discovery (to verify in Phase 2).
- **Each story card:** headline (publisher's), publisher, link to original, published time (UTC plus local), event date where it differs, region tags, category, "reported by N publishers", linked Theme.
- **Summary policy:** for official sources (public-sector releases), a short factual extract. For commercial publishers, **headline + link only** unless their terms allow more. Optional AI one-line summaries are labelled "AI-generated" and only appear when a key is configured.
- **Ranking:** a documented significance score (source tier, number of independent publishers, category weight, official-source bonus, Theme linkage, recency decay), not "newest first".
- **Deduplication:** cluster articles about the same underlying event within a rolling 72-hour window; show one card with "also reported by…".
- **Fact / claim / interpretation:** official releases are *observed facts*; publisher reports are *reported*; Theme analysis is *interpretation*.

### B. Probability Radar
Forecasts come in four **method tiers**, shown on every card:

| Tier | Meaning | Numeric probability? | Scored in tracker? | MVP examples |
|---|---|---|---|---|
| **A: Model** | Reproducible statistical model, code in repo, backtested | Yes | Yes | US recession within 12 months (yield-curve probit, the published Estrella–Mishkin approach); French presidential winner (existing Monte Carlo, after calibration) |
| **B: Reference class** | Base rate from a documented reference class, adjusted with stated reasons | Yes, rounded to 5 pts | Yes | "Bank of England cuts at its next meeting" (base rate of decisions in the same cycle phase plus documented adjustments); "UK CPI above X% at next release" (empirical distribution of monthly changes) |
| **C: Market-implied** | A comparator from a public market, not our forecast | Shown as a comparison only | Used as a **baseline** to beat | Public prediction-market prices where terms allow display |
| **D: Qualitative** | No defensible number | **No.** Uses wording ("plausible", "unlikely") with reasons | No (logged, unscored) | Geopolitical escalation, 5-year power shifts |

Each forecast card shows: question, probability (or qualitative label), tier, horizon (7d / 30d / 90d / 12m / 5y), created and updated dates, previous value and change, main drivers, evidence for and against, assumptions, what would change it, bull/base/bear, historical analogues, **resolution criteria and resolution source**, and confidence / data-quality notes.

**Probability is not confidence.** The card shows the probability and, separately, a *method confidence* (high / medium / low) explaining how much the method itself should be trusted.

Horizon rules: 7d and 30d are for scheduled events (rate decisions, data releases). 12m forecasts need a model or reference class. **5-year items are Tier D by default** unless a long-run base rate exists (for example "a G7 recession within 5 years").

### C. Historical Echoes
- A **curated knowledge base** of structured case studies (all 18 fields in the brief), stored as reviewed files in the repo with a citation on every factual claim and an evidence-quality grade per section.
- **MVP target: 12 case studies**, chosen to span eras and mechanisms (Architecture §5 lists the candidates and the source to verify for each). Each one is researched and checked before publication. Where evidence is thin (for example ancient prices), the case says so and shows ranges or qualitative descriptions, never invented precision.
- **Mechanism matching, not headline matching.** Themes and cases are tagged against the same mechanism taxonomy and the same structural attributes (monetary sovereignty, debt currency, creditor base, exchange regime, and so on). A match shows the **shared mechanisms, the important differences and the outcome**, ranked by a transparent overlap rule. **No similarity percentage in the MVP**: the display is "Strong / Partial / Weak mechanism overlap", with the overlapping features listed.
- An interactive **timeline** across 2,000 years, filterable by mechanism.
- Every match page states: *"A historical parallel is evidence about mechanisms, not a prediction of the outcome."*

### D. Market Impact
- **Benchmarks** (MVP): S&P 500, FTSE 100, CAC 40, DAX, STOXX Europe 600; US 10y Treasury, UK 10y gilt, German 10y Bund, French 10y OAT; GBP/USD, EUR/USD, EUR/GBP; gold; Brent crude. Every value shows its timestamp, source and staleness.
- **Two models, shown side by side:**
  1. *Historical event model*: the generalised version of the existing event study. How each benchmark actually moved over fixed windows (1d, 5d, 20d, 60d) around past events of the same type, as median and range across episodes, with N shown.
  2. *Factor model*: sensitivities **estimated** from rolling regressions of benchmark returns on rates, oil, FX and broad-equity factors, then applied to a scenario's stated shocks. The coefficients are published.
- When the two models disagree in direction or by more than their ranges, the page **says so explicitly**.
- An **impact matrix** per Theme: rows are assets, columns are scenarios, cells show direction, range, horizon and the model used.
- Observed past returns and estimated future impacts are visually distinct (solid vs hatched, "observed" vs "estimated" labels).
- The France module keeps its CAC 40 per-stock heatmap, replay and portfolio exposure (portfolio analysis moves fully into the browser).

### E. Economic Scenarios
- Each Theme has bull / base / bear scenarios. Each scenario is a **causal chain** of 3–7 steps (for example *escalation → supply disruption → oil +X% → headline CPI → central-bank reaction → financing costs → growth/equities*). Every link is tagged as *observed*, *historical evidence* or *assumption*.
- Each scenario shows: probability only if a Tier A/B forecast backs it (otherwise qualitative), assumptions, macro consequences, market consequences (from section D), benefiting and exposed sectors, historical precedents, signposts to monitor (linked to live indicators where data exists), and timing.
- Scenarios across Themes may reference each other ("feeds into: Fed easing cycle"). An **interactive scenario simulator is deferred** until the factor model is validated.

### F. Prediction Tracker
- A **public, append-only registry**. Every forecast has a permanent ID (for example `MER-2026-0007`), the original probability, the forecast date, horizon, resolution deadline, resolution criteria, the evidence and model version at forecast time, and every later update as a new snapshot.
- **Integrity guarantees:** registry files are append-only JSON Lines in the public Git repo. Each snapshot includes the hash of the previous one. An automated check fails the build if any existing record is edited or deleted. Anyone can verify the history on GitHub.
- **Scoring (resolved forecasts only):** Brier score, log loss (binary questions), calibration chart (reliability diagram with sample counts per bin), and breakdowns by category, horizon, probability bucket, method tier and time, each compared against baselines (base rate, 50%, "no change", and market-implied where available).
- **Small-sample honesty:** every metric shows N. Below N = 30 the page shows a "too few resolved forecasts to judge" banner instead of headline scores. At launch the tracker will truthfully show **0 resolved forecasts**.
- **Pre-registry history:** the owner's local SQLite contains daily French-election snapshots since November 2026. These can be imported but will be marked "pre-registry, not independently timestamped" and excluded from headline scores.

## 7. Navigation and pages

Top-level (desktop top bar; mobile bottom tab bar with 4 primary tabs plus "More"):

**Overview · Intelligence · Radar · History · Markets · Scenarios · Tracker · Methodology**

| Route | Purpose |
|---|---|
| `/` | Overview: top 3 developments, biggest probability moves, featured historical echo, market snapshot, tracker headline |
| `/intelligence`, `/intelligence/[storyId]` | Story feed (filter by region and category); story detail |
| `/themes/[slug]` | Theme dossier, the main analytic page and the main share target |
| `/radar`, `/radar/[forecastId]` | Forecast list (filter by horizon, region, tier); forecast detail with history chart |
| `/history`, `/history/[caseSlug]` | Timeline and case library; case-study page |
| `/markets`, `/markets/[asset]` | Benchmark board and impact matrices |
| `/scenarios`, `/scenarios/[slug]` | Scenario chains (reuses the existing route name; the old content moves under France) |
| `/tracker` | Registry, scores, calibration |
| `/methodology`, `/sources` | Published methods, source register, data freshness |
| `/regions/france/*` | Existing France 2027 election, CAC 40, replay and portfolio features, retained. Old URLs redirect. |

Every detail page has its own URL, `<title>`, description and Open Graph image so links preview well on LinkedIn and X.

## 8. Visual direction

Keep and refine the existing tokens: near-black surfaces, a neutral grey scale, mono uppercase micro-labels. Add one accent for "observed", one for "estimated" and a red/green diverging scale for impacts that is colour-blind safe and always paired with +/− signs. Probability is shown as a horizontal bar with a tick for the previous value, never as gauges or decorative dials. Historical timelines use a log-scaled time axis so 300 CE and 2008 can sit on one screen. On mobile, the layout is single-column cards with tables turning into stacked rows; nothing is wider than the viewport.

## 9. Explicitly out of scope for the MVP

Accounts, subscriptions, payments, personalised dashboards, server-side portfolios, notifications or email, an interactive scenario simulator, more than 12 historical cases, numeric probabilities for geopolitical questions, any use of Tilt outputs, and any paid API.

## 10. Where this plan pushes back on the brief

- **"Analyse every story with history, scenarios and market impact"** → only via Themes. Per-article analysis without a paid model would be unsupported narrative.
- **"All five horizons"** → supported by the data model, but each question gets only the horizons its method supports.
- **"Probabilities for geopolitical escalation"** → qualitative (Tier D) until a reference-class method is documented.
- **">1,000 years of history"** → the architecture supports BCE dates and uncertain chronology from day one; the MVP content is 12 cases, some pre-1000 CE.
- **"Similarity scores"** → ordinal overlap levels with listed reasons; numeric scores only once the matching is shown to add forecasting value.
- **Engineering handoff's suggestion of Vercel + Fly.io** → not £0-compatible for a product with commercial intent (Architecture §8).
