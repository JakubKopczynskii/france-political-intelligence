# Roadmap — Project Meridian (working name)

Status: **Phase 1 proposal, awaiting owner approval.** Effort is in *build sessions* (one focused agent session of a few hours, plus owner review). These are estimates, not commitments.

Prioritisation rule: **(user value × reliability) ÷ effort**, with one override: anything that protects credibility (the forecast registry, provenance, calibration) comes before anything that only looks good.

---

## Implementation status (13 December 2026, branch `claude/global-intelligence-mvp`)

| Phase | Status |
|---|---|
| 2. Core MVP | Built: data providers (25 series), official-feed news pipeline, 6 themes, market board, event study and factor model, static frontend with all six areas and three layers, responsive navigation. |
| 3. Historical and prediction systems | Built: 17 cases (AI-assisted drafts, not yet owner-reviewed), mechanism matching, append-only hash-chained registry, 4 forecast models, automatic resolution, scoring and calibration. |
| 4. Public proof of concept | Prepared, not enabled: static export works; the scheduled update and Pages deploy workflow is in `docs/deploy/` awaiting owner approval. |
| 5. Later | Not started. |

## Phase 2: Core MVP, one complete vertical slice first

### 2.0 Foundations and fixes (1 session)
- Add `yfinance` to requirements; document venv setup; fix `.env.example` and `start.sh` (`backend/.env`); remove the dead Reuters feed; add the scheduled RSS job.
- Feature branch, CI workflow (pytest + tsc + lint + build) on every push. Secret-scan script.
- Source register skeleton (`research/sources/register.yaml`), with licence fields for every existing source.
- **Exit:** a fresh clone installs and runs with every job either working or clearly logged as unavailable. CI is green.

### 2.1 Static publishing spine (1–2 sessions)
- `engine/run_daily.py` and `engine/publish.py` → `public-data/` plus `manifest.json`.
- Frontend `DATA_MODE=static`, `output: 'export'`, freshness banner. Responsive navigation shell (desktop top bar, mobile bottom bar) with the 8 sections, some initially "coming soon".
- **Exit:** `npm run build:static` produces a site that runs from files with no backend. Mobile layout verified with Playwright screenshots at 390 px and 1440 px.

### 2.2 The vertical slice, one Theme end to end (2–3 sessions)
Theme: **"UK fiscal credibility and gilt yields"**. It suits the UK emphasis, has strong free official data (BoE, ONS, DMO, OBR) and a rich precedent set (1976 IMF loan, 2022 LDI crisis, Habsburg defaults as a contrast case).
1. Real official-source news ingested, clustered, classified and linked to the Theme.
2. Theme dossier: the three layers, mechanisms, causal scenario chains.
3. Two or three historical cases researched to full standard (for example 2022 LDI, 1976 IMF, plus one pre-modern contrast).
4. Mechanism matching shown with similarities and differences.
5. Market impact: gilt yields, GBP, FTSE 100. Event-study model plus a first estimated-beta factor model, with disagreement shown.
6. A Tier B forecast (for example "BoE cuts Bank Rate at its next MPC meeting") written to the **append-only registry**, with its resolution criteria.
- **Exit:** a visitor can go from a real headline to a forecast and see how every number was produced. Registry immutability tests pass.

### 2.3 Broaden to the six sections (2–3 sessions)
- 4–6 Themes covering UK, euro area (France module folded in), US and China.
- Probability Radar with the Tier A recession probit (backtested) and 3–5 Tier B forecasts; Tier D cards for geopolitical items.
- Markets board with the 15 benchmarks (raw values only where redistribution is allowed).
- Overview page built from the real sections.
- France module retained at `/regions/france/*`, with redirects from the old URLs. Portfolio exposure moved into the browser.

## Phase 3: Historical and prediction systems (3–4 sessions)
- Grow to **12 verified case studies** (Architecture §5.3), at least 3 before 1500 CE, each with citations per section and evidence grades. Owner review gate per case.
- Timeline view (log time axis), case library, filtering by mechanism.
- Resolver (manual resolution records via pull request; automatic for data-release questions), scorer, calibration page, baselines, small-sample banners.
- **French presidential calibration:** σ fitted and correlated bloc error added, backtested on 2017/2022. Only then is the 2027 winner forecast registered. *Deadline-driven: the first round is set for 18 April 2027 in the app's calendar (re-verify against the official decree).* This is the platform's first high-visibility forecast to resolve, so it should be registered **by January 2027** to carry a meaningful track record.
- Public `/methodology` page rewritten from the actual code.

## Phase 4: Public proof of concept (1–2 sessions, **needs owner approval to deploy**)
- Re-verify GitHub Pages / Actions terms and limits; write `docs/DEPLOYMENT.md`.
- Daily Actions workflow: run the engine → commit `public-data/` to the `data` branch → build → deploy Pages. Health check for stale data.
- Pre-rendered Open Graph images per Theme, case and forecast; share buttons with prefilled text.
- CSP, link validation, final secret scan, accessibility pass (keyboard, contrast, screen-reader labels).
- **Exit:** a live public URL, confirmed by fetching it, with no registration and a £0 bill. The site is not called live before that check.

## Phase 5: Traction and later (not built until usage justifies it)

| Priority | Item | Trigger to start |
|---|---|---|
| 1 | Weekly "what changed" brief page (auto-generated from registry diffs) | Return visitors exist |
| 2 | Wider coverage: Japan, India, Gulf; more official feeds | Coverage requests or traffic from those regions |
| 3 | More case studies (target 30+), community suggestions via GitHub issues | Historical pages show engagement |
| 4 | Richer models: nowcasts, Bayesian updating, ensemble with market-implied | 30+ resolved forecasts to evaluate against |
| 5 | Scenario simulator (sliders driving the factor model) | Factor model validated out of sample |
| 6 | Alerts (email/Telegram) | Requires a server and a privacy policy; free tiers re-assessed |
| 7 | Accounts, personal dashboards, saved portfolios | Clear demand; needs a backend DB (Postgres) and GDPR work |
| 8 | Professional tier: data downloads, API, embeddable widgets | Evidence of professional users |
| 9 | Mobile apps (start as an installable web app) | Mobile share of traffic, retention |
| 10 | French/English toggle | French audience share |

## Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Market-data licensing (Yahoo) blocks public price display | High | Medium | `derived_only` flag; official sources for yields, FX and oil; index levels shown only as returns |
| Publisher RSS terms forbid public reuse | Medium | Medium | Official sources first; headline + link only; per-source register |
| Early forecasts look bad on a small sample | High | Medium | Sample-size banners; baselines; no headline score below N = 30 |
| Historical content errors damage credibility | Medium | High | Citation-per-section rule, evidence grades, owner review gate, visible corrections log |
| Overconfident French 2027 forecast goes public | High if unchanged | High | Calibrate before registering (Phase 3) |
| Actions schedule disabled or delayed; feeds break | Medium | Medium | Stale-data banner, health check, `DataFetchLog` surfaced on `/sources` |
| Scope creep (the brief is very large) | High | High | Vertical slice first; Phase 5 items gated on usage triggers |
| GitHub Pages commercial-use limits if monetised | Low now | Medium | Cloudflare Pages fallback; site is portable static files |
| Optional Groq free tier changes or models retire | Medium | Low | AI is optional; deterministic path is the default and is tested |

## Decisions needed from the owner before Phase 2

1. **Approve static-first** (GitHub Pages + Actions, public repo) as the public architecture.
2. **Approve the Theme model** (curated dossiers; stories attach to them) instead of per-article AI analysis.
3. **Approve the forecast tier system**, including "no numeric probability" for geopolitical and most 5-year questions.
4. **Accept the market-data rule:** equity index levels from Yahoo are not republished raw on the public site.
5. **Choose the first vertical-slice Theme** (proposed: UK fiscal credibility and gilt yields).
6. **GitHub push access:** this session could read the repository, but GitHub refused write access for this organisation (see the delivery note). Either install the Claude GitHub App on the repository or push the branch yourself.
7. Keep the France 2027 module prominent until the May 2027 resolution? (Recommended: yes, as the first flagship scored forecast.)
