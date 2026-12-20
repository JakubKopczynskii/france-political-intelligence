"""
Three-company coverage: which news matters for NVDA, AAPL or MBG.DE, why, what history says and what the numbers support.

Pipeline for each story already collected by meridian.news (official feeds, publisher feeds, GDELT):
  channels      whole-word keyword matches against research/company_channels.yaml
  relevance     a company is relevant only through a channel it is actually exposed to (research/companies/*.yaml),
                or when it is named in a story that has an economic category
  importance    transparent weighted sum, every part shown
  analogues     structured similarity against verified events: shared channels, company, kind, market regime
  impact        reference classes of earlier events, Bayesian update, tiers B/C/D (never A), baseline distribution
No language model decides relevance, similarity, probabilities or returns. The local model's one-line summary, when
present, is shown separately and labelled.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from functools import lru_cache

import numpy as np
import pandas as pd
import yaml

from meridian import bigcycle as BC
from meridian import equity as E
from meridian import events_meta as EM
from meridian import newsclass as NC
from meridian import similarity as SIM
from meridian.paths import RESEARCH_DIR

MACRO_CHANNELS = {"rates_valuation", "fx", "energy_costs", "consumer_demand"}
BROAD_TRADE = {"tariffs", "us_china_trade"}
SWEEPING_TERMS = ["reciprocal tariffs", "all imports", "across-the-board", "Section 232"]
PRODUCT_TERMS = {
    "NVDA": ["chip", "chips", "semiconductor", "semiconductors", "GPU", "AI", "data center", "Taiwan", "TSMC", "export controls"],
    "AAPL": ["smartphone", "smartphones", "iPhone", "electronics", "consumer electronics", "computers", "semiconductor", "semiconductors", "chips", "India", "Vietnam"],
    "MBG.DE": ["car", "cars", "auto", "autos", "automobile", "vehicle", "vehicles", "steel", "aluminium", "aluminum", "EV", "EVs"],
}
NEEDS_MENTION = {"guidance_earnings", "corporate_governance"}      # generic words: only count when the company is named
KIND_WEIGHT = {"policy": 1.0, "geopolitical": 1.0, "earnings": 1.0, "regulation": 0.9, "corporate": 0.9,
               "demand": 0.8, "macro": 0.5}
CONFIDENCE_FACTOR = {"high": 1.0, "medium": 0.85, "low": 0.6}
COMPANY_TERMS = {"NVDA": ["NVIDIA", "Nvidia", "Jensen Huang"], "AAPL": ["Apple", "iPhone", "Tim Cook"],
                 "MBG.DE": ["Mercedes-Benz", "Mercedes", "Daimler"]}
IMPORTANCE_WEIGHTS = {"source_credibility": 0.20, "economic_significance": 0.15, "market_sensitivity": 0.20,
                      "company_exposure": 0.25, "novelty": 0.10, "geographic_reach": 0.05, "breadth": 0.05}
BIGCYCLE_MAP = BC.config()["channel_dimensions"]      # only channels with a real macro link; most stories get none
STRENGTH = [(0.65, "strong"), (0.50, "moderate"), (0.35, "weak")]
HORIZON_ORDER = ["d1", "d2", "d3", "d5", "c7", "c14", "c30", "c60", "c90", "c180", "c270", "c365"]
SHORT, MEDIUM, LONG = {"d1", "d2", "d3", "d5", "c7"}, {"c14", "c30", "c60", "c90"}, {"c180", "c270", "c365"}
HORIZON_METHOD = {
    "short": "Reference class of earlier events at the same window (event study).",
    "medium": "Reference class of earlier events at the same window; not extrapolated from the short-term reaction.",
    "long": "No event-conditional estimate: only the unconditional baseline distribution (Tier C), because the sample "
            "of events cannot support a one-year estimate."}


def _found(word: str, text: str, case_sensitive: bool = False) -> bool:
    flags = 0 if case_sensitive or (len(word) <= 3 and word.isupper()) else re.I
    return re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text, flags) is not None


@lru_cache(maxsize=1)
def media() -> dict:
    return yaml.safe_load((RESEARCH_DIR / "coverage_media.yaml").read_text(encoding="utf-8")) or {}


def image_for(channel_ids: list[str], ticker: str) -> dict | None:
    """An openly licensed illustration (never a photo of the event): the first channel with a picture, else the company's."""
    m = media()
    key = next((c for c in channel_ids if c in m), f"company:{ticker}")
    pic = m.get(key)
    if not pic:
        return None
    return {"url": pic["url"], "page": pic["page"], "license": pic["license"], "credit": pic["credit"],
            "caption": pic["caption"], "kind": "illustration"}


@lru_cache(maxsize=1)
def scenarios() -> dict:
    return yaml.safe_load((RESEARCH_DIR / "company_scenarios.yaml").read_text(encoding="utf-8"))["scenarios"]


def match_channels(text: str) -> dict[str, list[str]]:
    out = {}
    for cid, ch in E.channels().items():
        hits = [k for k in ch["keywords"] if _found(k, text)]
        if hits:
            out[cid] = hits
    return out


def mentions(text: str) -> dict[str, list[str]]:
    return {t: [w for w in words if _found(w, text, case_sensitive=True)] for t, words in COMPANY_TERMS.items()}


# ------------------------------------------------------------------ relevance and importance

def relevance(text: str, categories: list[str]) -> tuple[list[dict], dict[str, list[str]]]:
    matched = match_channels(text)
    named = mentions(text)
    out = []
    for t, co in E.companies().items():
        exposed = {x["channel"]: x for x in co["exposures"]}
        hits = [c for c in matched if c in exposed]
        strong = [c for c in hits if c not in MACRO_CHANNELS and c not in NEEDS_MENTION]
        if not named[t]:
            # generic trade words alone do not make a story material: it must touch what this company makes or buys
            strong = [c for c in strong if c not in BROAD_TRADE or any(_found(w, text) for w in PRODUCT_TERMS[t] + SWEEPING_TERMS)]
        gated = [c for c in hits if c in NEEDS_MENTION and named[t]]
        macro = [c for c in hits if c in MACRO_CHANNELS]
        ok = bool(strong or gated) or (bool(named[t]) and (bool(hits) or bool(categories))) or len(macro) >= 2
        if not ok:
            continue
        used = strong + gated + (macro if (strong or gated or named[t] or len(macro) >= 2) else [])
        weights = sorted((KIND_WEIGHT[E.channels()[c]["kind"]] * CONFIDENCE_FACTOR[exposed[c]["confidence"]], c) for c in used)[::-1]
        score = (0.45 if named[t] else 0.0) + (weights[0][0] * 0.55 + 0.1 * (len(weights) - 1) if weights else 0.0)
        reasons = []
        if named[t]:
            reasons.append(f"Names {co['name'].split()[0]} ({', '.join(named[t])}).")
        for _, c in weights:
            reasons.append(f"Matches “{E.channels()[c]['label']}” (words: {', '.join(matched[c][:3])}). "
                           f"Exposure: {exposed[c]['mechanism'].strip()} Evidence confidence: {exposed[c]['confidence']}.")
        out.append({"ticker": t, "score": round(min(score, 1.0), 2), "mentioned": bool(named[t]),
                    "channels": [c for _, c in weights], "reasons": reasons})
    out.sort(key=lambda r: -r["score"])
    return out, matched


def importance(story: dict, rel: list[dict], now: datetime) -> dict:
    from meridian.news import CATEGORIES
    cat_w = max((CATEGORIES[c]["weight"] for c in story.get("categories", []) if c in CATEGORIES), default=0.3)
    chans = {c for r in rel for c in r["channels"]}
    mkt = max((KIND_WEIGHT[E.channels()[c]["kind"]] for c in chans), default=0.3)
    age_h = max(0.0, (now - datetime.fromisoformat(story["published_at"])).total_seconds() / 3600)
    npub = 1 + len(story.get("also_reported_by", []))
    parts = [
        ("source_credibility", 1.0 if story["source_kind"] == "official" else 0.8,
         "Official release" if story["source_kind"] == "official" else "Publisher report, headline only"),
        ("economic_significance", cat_w, "Weight of the strongest economic category"),
        ("market_sensitivity", mkt, "Policy, geopolitical and earnings channels weigh most; macro least"),
        ("company_exposure", max((r["score"] for r in rel), default=0.0), "Strongest company relevance score"),
        ("novelty", round(float(np.exp(-age_h / 48)), 2), f"{age_h:.0f} hours since publication (half-life about 33 hours)"),
        ("geographic_reach", 1.0 if len(story.get("regions", [])) >= 2 else 0.5, f"{len(story.get('regions', []))} region(s) tagged"),
        ("breadth", min(1.0, 0.4 + 0.2 * npub), f"{npub} publisher(s) reporting this event"),
    ]
    score = sum(v * IMPORTANCE_WEIGHTS[n] for n, v, _ in parts)
    return {"score": round(score * 100), "parts": [{"name": n, "value": round(v, 2), "weight": IMPORTANCE_WEIGHTS[n], "note": note}
                                                   for n, v, note in parts],
            "not_assessed": ["Surprise relative to expectations (no consensus data)", "Whether the market had already priced it in"]}


# ------------------------------------------------------------------ analogues

def _regime_similarity(now: dict, then: dict) -> tuple[float, list[str]]:
    parts, notes = [], []
    if now.get("us_10y_pct") is not None and then.get("us_10y_pct") is not None:
        d = abs(now["us_10y_pct"] - then["us_10y_pct"])
        parts.append(1 - min(1, d / 2))
        notes.append(f"US 10-year yield {then['us_10y_pct']:.1f}% then, {now['us_10y_pct']:.1f}% now")
    if now.get("vix") is not None and then.get("vix") is not None:
        d = abs(now["vix"] - then["vix"])
        parts.append(1 - min(1, d / 15))
        notes.append(f"VIX {then['vix']:.0f} then, {now['vix']:.0f} now")
    return (float(np.mean(parts)) if parts else 0.5), notes


def analogues(ticker: str, channel_ids: list[str], studies: list[dict], now_regime: dict, limit: int = 3,
              story_importance: float | None = None) -> list[dict]:
    """Closest verified precedents, scored by similarity.py (company-specific weights, evidence for and against, sensitivity)."""
    ranked = SIM.rank(ticker, channel_ids, studies, now_regime, story_importance, limit)
    events = {e["id"]: e for e in E.events()}
    out = []
    for c in ranked["matches"][:limit]:
        s, ev = c["study"], events[c["study"]["event_id"]]
        sim = SIM.explain(c, ticker)
        out.append({"event_id": ev["id"], "title": ev["title"], "date": str(ev["date"]), "company": s["ticker"],
                    "for_company": ticker, "summary": ev["summary"].strip(), "similarity": sim,
                    "similarities": sim["supporting"], "differences": sim["contradicting"],
                    "may_fail": ev.get("limits", []) + ev.get("confounders", []),
                    "sample": {"cluster": EM.cluster_of(ev["id"])},
                    "observed": {k: s["windows"].get(k) for k in ("d0", "t1", "t5", "c30", "c90", "c365")},
                    "direction": s["direction"], "sources": ev["sources"]})
    return out


# ------------------------------------------------------------------ impact estimates

def _noise_sd(baseline: dict, horizon: str) -> float:
    d = baseline["horizons"][horizon]["abnormal_no_drift"]
    return max((d["p75"] - d["p25"]) / 1.349, 0.5)


def impact(ticker: str, channel_ids: list[str], studies: list[dict], baselines: dict) -> dict:
    """Event-conditional estimate by direction, and horizon. Tier B only with enough independent events, else D."""
    kinds = sorted({E.channels()[c]["kind"] for c in channel_ids})
    kind = kinds[0] if len(kinds) == 1 else None
    out = {}
    for direction in ("adverse", "favourable"):
        cls = E.reference_class(ticker, channel_ids, direction, studies, kind)
        n_own, n_pool = EM.effective_n(cls["own"]), EM.effective_n(cls["pooled"])      # independent clusters, not rows
        tier, basis = E.tier_for(n_own, n_pool)
        chosen = cls["own"] if basis == "own" else cls["pooled"]
        rows = {}
        for h in HORIZON_ORDER:
            horizon_tier = "C" if h in LONG else tier
            method = "short" if h in SHORT else "medium" if h in MEDIUM else "long"
            base = baselines[ticker]["horizons"][h]
            row = {"label": E.HORIZON_LABEL[h], "tier": horizon_tier, "method": HORIZON_METHOD[method],
                   "baseline": {"stock": base["stock"], "benchmark": base["benchmark"], "abnormal": base["abnormal_no_drift"]}}
            if h not in LONG:
                own = E.summarise(E.abnormal_values(cls["own"], h))
                pooled = E.summarise(E.abnormal_values(cls["pooled"], h))
                row["own"], row["pooled"] = own, pooled
                obs = EM.cluster_means(chosen, h)                      # one value per independent cluster
                row["sample"] = {"raw_observations": len(E.abnormal_values(chosen, h)), "effective_independent": len(obs)}
                row["cluster_bootstrap_ci90"] = EM.cluster_bootstrap_ci(obs)
                if tier == "B" and len(obs) >= E.MIN_FOR_BAYES:
                    sd = _noise_sd(baselines[ticker], h)
                    post = E.bayes_update(obs, sd, sd)
                    row["bayes"] = {"base_case": post,
                                    "sensitivity": [{"prior_sd_multiplier": m, **E.bayes_update(obs, sd * m, sd)} for m in (0.5, 2.0)],
                                    "assumptions": "Prior: no effect, with a spread equal to the normal 'no-drift' spread of abnormal returns "
                                                   "at this horizon. Each independent cluster of past events is one noisy observation "
                                                   "of the same spread; several observations of one episode are averaged first."}
                    beta = baselines[ticker]["beta"]
                    bench_mid = base["benchmark"]["median"]
                    row["expected"] = {"abnormal_pct": post["posterior_mean"], "benchmark_pct": bench_mid,
                                       "total_pct": round(post["posterior_mean"] + beta * bench_mid, 2),
                                       "note": "Total = abnormal + beta × the benchmark's unconditional median. A stock fall does not mean the news caused all of it."}
            rows[h] = row
        out[direction] = {"tier": tier, "basis": basis, "events_own": n_own, "events_pooled": n_pool,
                          "effective_independent": {"own": n_own, "pooled": n_pool},
                          "raw_observations": {"own": len(cls["own"]), "pooled": len(cls["pooled"])},
                          "poolable_channels": cls["poolable_channels"],
                          "kind": kind, "events": sorted({s["event_id"] for s in chosen}),
                          "horizons": rows}
    return out


def reaction_so_far(ticker: str, published_at: str) -> dict | None:
    """What the stock and its benchmark have actually done since a story was published (observed, last close)."""
    co = E.companies()[ticker]
    px = E.prices(co["series"])
    ts = datetime.fromisoformat(published_at)
    close_hour = 16 if ticker == "MBG.DE" else 21        # approx. UTC hour of the local close
    timing = "after_close" if ts.hour >= close_hour or ts.hour < 7 else "intraday"
    pos = E.locate(px.index, ts.date(), timing)
    if pos is None or pos >= len(px):
        return None
    bench = E.prices(co["benchmarks"]["primary"]).reindex(px.index, method="ffill")
    base = pos - 1
    r = px.iloc[-1] / px.iloc[base] - 1
    b = bench.iloc[-1] / bench.iloc[base] - 1
    return {"since": px.index[pos].date().isoformat(), "until": px.index[-1].date().isoformat(),
            "stock_pct": E._pct(r), "benchmark_pct": E._pct(b), "benchmark": co["benchmarks"]["primary"],
            "excess_pct": E._pct(r - b),
            "note": "Observed from the close before the first tradable session after publication to the latest close. Includes everything else that happened."}


# ------------------------------------------------------------------ build

def build(stories: list[dict], studies: list[dict], baselines: dict, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    regime_now = E.regime()
    impacts: dict[str, dict] = {}
    out = []
    for s in stories:
        text = f"{s['title']} {s.get('summary') or ''} {s.get('snippet') or ''}"
        rel, matched = relevance(text, s.get("categories", []))
        if not rel:
            continue
        imp = importance(s, rel, now)
        channels_all = [c for r in rel for c in r["channels"]]
        story_analogues, impact_keys, reactions = [], {}, {}
        for r in rel:
            key = f"{r['ticker']}|{','.join(sorted(r['channels']))}"
            impact_keys[r["ticker"]] = key
            if key not in impacts:
                impacts[key] = impact(r["ticker"], r["channels"], studies, baselines)
            story_analogues += analogues(r["ticker"], r["channels"], studies, E.regime_for(r["ticker"]), limit=2,
                                         story_importance=imp["score"] / 100)
            reactions[r["ticker"]] = reaction_so_far(r["ticker"], s["published_at"])
        seen, merged = set(), []
        for a in sorted(story_analogues, key=lambda x: -x["similarity"]["score"]):
            if (a["event_id"], a["for_company"]) not in seen:
                seen.add((a["event_id"], a["for_company"]))
                merged.append(a)
        n_pub = 1 + len(s.get("also_reported_by", []))
        status = ("Official release" if s["source_kind"] == "official"
                  else f"Reported by {n_pub} publishers" if n_pub > 1 else "Single publisher report")
        ai = s.get("story") or {}
        classification = NC.classify(text, {**s, "ai_summary": ai.get("summary")}, rel, imp)
        out.append({
            "id": s["id"], "title": s["title"], "url": s["url"], "publisher": s["publisher"], "source_id": s["source_id"],
            "source_kind": s["source_kind"], "published_at": s["published_at"], "event_time": None,
            "event_time_note": "Not identified: only the publication time is available.",
            "regions": s.get("regions", []), "categories": s.get("categories", []),
            "entities": {"companies": [r["ticker"] for r in rel if r["mentioned"]],
                         "channels": [{"id": c, "label": E.channels()[c]["label"], "words": matched[c][:4]} for c in dict.fromkeys(channels_all)]},
            "relevance": rel, "importance": imp,
            "verification": {"status": status, "publishers": n_pub, "also_reported_by": s.get("also_reported_by", []),
                             "note": "Several publications of the same announcement count as one event, not independent evidence."},
            "source_quality": "official" if s["source_kind"] == "official" else "publisher",
            "provenance": f"Collected {now.date().isoformat()} from {s['publisher']} via {s['source_id']}; headline"
                          + (" and official summary" if s.get("summary") else "") + " only.",
            "summary": s.get("summary"), "ai_summary": ai.get("summary") or None, "why_it_matters": ai.get("why_it_matters") or None,
            "image": image_for([c for r in rel for c in r["channels"]], rel[0]["ticker"]),
            "analogues": merged[:4],
            "analogue_note": None if merged else "No reliable precedent in the verified event library (similarity below the weak threshold).",
            "impact_keys": impact_keys, "reaction_so_far": reactions,
            "classification": classification, "available_at": now.isoformat(timespec="seconds"),
            "bigcycle_dimensions": sorted({d for c in channels_all for d in BIGCYCLE_MAP.get(c, [])}),
            "scenario_channels": [c for c in dict.fromkeys(channels_all) if c in scenarios()],
        })
    NC.annotate_novelty(out)
    out.sort(key=lambda x: (-x["importance"]["score"], x["published_at"]), reverse=False)
    return {"generated_at": now.isoformat(), "regime_now": regime_now, "stories": out, "impacts": impacts}
