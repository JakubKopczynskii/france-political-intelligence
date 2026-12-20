"""Transparent analogue scoring: how comparable is a past verified event to a news story about one company?

Deterministic and closed-vocabulary: every dimension is computed from the channel vocabulary, the verified event
metadata and point-in-time market data. No language model takes part. The score is a similarity index between 0 and 1.
It is NOT a probability that history will repeat, and the weights are judgements, not fitted values.

Dimensions (each 0..1). A dimension is used only when both sides have the information; weights of the unused ones
are redistributed pro rata, and the dimensions used are reported.

  mechanism   primary transmission channel match, plus overlap of all channels (primary + secondary)
  exposure    same company and role (direct/indirect); for a peer, whether the story company is itself exposed to the
              event's channels according to its documented exposures
  macro       rates level, curve proxy and volatility, company-specific series, as of each date
  regime      equity trend, sector trend, FX and energy where relevant to the company
  political   geopolitical and political-environment tags (Jaccard); "none" on both sides carries no information
  magnitude   size class of the event (high/medium/low) against the size implied by the story's importance

Weights per company (rationale):
  NVDA   mechanism .35, exposure .15, macro .10, regime .10, political .20, magnitude .10
         Its past reactions were driven by US-China technology controls and AI spending; the political environment
         that produced a rule matters for how it was enforced, so it gets a high weight.
  AAPL   mechanism .35, exposure .20, macro .10, regime .15, political .10, magnitude .10
         The shares trade on consumer and valuation conditions, so regime matters more; company role matters
         because most Apple events are company-specific (guidance, rulings).
  MBG.DE mechanism .30, exposure .15, macro .15, regime .15, political .15, magnitude .10
         Rates, FX and energy are part of how European carmakers react to policy shocks, so macro and regime
         together carry 30%.

Quality classes (structural, heuristic; NOT statistically calibrated):
  strong        score >= 0.65, shares the primary mechanism, has usable price data and evidence quality A or B, and stays in the
                top matches under every alternative weighting scheme
  moderate      score >= 0.50, shares at least one mechanism, has usable price data and evidence quality A or B
  weak          score >= 0.35 and shares at least one mechanism
  insufficient  anything else that shares a mechanism: shown only as a count, never as a precedent
"""
from __future__ import annotations

import numpy as np

from meridian import equity as E
from meridian import events_meta as EM

DIMENSIONS = ("mechanism", "exposure", "macro", "regime", "political", "magnitude")
WEIGHTS = {
    "NVDA": {"mechanism": .35, "exposure": .15, "macro": .10, "regime": .10, "political": .20, "magnitude": .10},
    "AAPL": {"mechanism": .35, "exposure": .20, "macro": .10, "regime": .15, "political": .10, "magnitude": .10},
    "MBG.DE": {"mechanism": .30, "exposure": .15, "macro": .15, "regime": .15, "political": .15, "magnitude": .10},
}
# Alternative schemes used only to test how fragile the ranking is.
ALT_SCHEMES = {
    "equal": {d: 1 / len(DIMENSIONS) for d in DIMENSIONS},
    "mechanism_heavy": {"mechanism": .60, "exposure": .10, "macro": .05, "regime": .05, "political": .10, "magnitude": .10},
    "context_heavy": {"mechanism": .20, "exposure": .10, "macro": .20, "regime": .20, "political": .20, "magnitude": .10},
}
THRESHOLDS = (("strong", 0.65), ("moderate", 0.50), ("weak", 0.35))

# distance at which a variable counts as completely different
MACRO_SCALE = {"us_10y_pct": 2.0, "us_2y_pct": 2.0, "de_10y_pct": 2.0, "ea_10y_aaa_pct": 2.0, "vix": 15.0}
REGIME_SCALE = {"ndx_1y_pct": 40.0, "spx_1y_pct": 30.0, "sox_1y_pct": 60.0, "dax_1y_pct": 30.0, "stoxx600_1y_pct": 30.0,
                "exv5_1y_pct": 40.0, "eurusd_1y_pct": 15.0, "brent_1y_pct": 60.0}
REGIME_LABEL = {"us_10y_pct": "US 10-year yield", "us_2y_pct": "US 2-year yield", "de_10y_pct": "German 10-year yield",
                "ea_10y_aaa_pct": "euro-area AAA 10-year yield", "vix": "VIX", "ndx_1y_pct": "Nasdaq-100 trailing year",
                "spx_1y_pct": "S&P 500 trailing year", "sox_1y_pct": "semiconductor index trailing year",
                "dax_1y_pct": "DAX trailing year", "stoxx600_1y_pct": "STOXX 600 trailing year",
                "exv5_1y_pct": "European autos trailing year", "eurusd_1y_pct": "EUR/USD trailing year",
                "brent_1y_pct": "Brent trailing year"}

# Story-side tags (the current environment) for channels; the story itself carries no structured tags.
CHANNEL_GEO = {"export_controls": ["us_china_tech_controls"], "us_china_trade": ["us_china_trade_war"],
               "tariffs": ["us_tariff_regime_2025"], "taiwan_supply": ["taiwan_risk"], "china_demand": [],
               "ev_policy": ["eu_china_trade"]}
CURRENT_POLITICAL = ["us_trump_2"]


def _closeness(now: dict, then: dict, scale: dict) -> tuple[float | None, list[str]]:
    parts, notes = [], []
    for k, sc in scale.items():
        a, b = now.get(k), then.get(k)
        if a is None or b is None:
            continue
        parts.append(1 - min(1.0, abs(a - b) / sc))
        unit = "" if k == "vix" else "%"
        if abs(a - b) / sc > 0.4:
            notes.append(f"{REGIME_LABEL[k]} was {b:.1f}{unit} then and is {a:.1f}{unit} now")
    return (float(np.mean(parts)) if parts else None), notes


def _jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def _levels(importance_score: float | None) -> str | None:
    if importance_score is None:
        return None
    return "high" if importance_score >= 0.66 else "medium" if importance_score >= 0.4 else "low"


def dimensions(ticker: str, story_channels: list[str], study: dict, now_regime: dict, story_importance: float | None = None) -> dict:
    """Each dimension's value (or None if not measurable) with the notes behind it."""
    ev = next(e for e in E.events() if e["id"] == study["event_id"])
    meta = EM.meta()[ev["id"]]
    sc = set(story_channels)
    primary = meta["mechanism"]
    ev_all = {primary, *(meta.get("secondary") or []), *study["channels"]}
    same = study["ticker"] == ticker
    notes: dict[str, dict[str, list[str]]] = {d: {"supports": [], "contradicts": []} for d in DIMENSIONS}

    # mechanism
    mech = 0.6 * (1.0 if primary in sc else 0.0) + 0.4 * _jaccard(sc, ev_all)
    notes["mechanism"]["supports" if primary in sc else "contradicts"].append(
        "Same primary mechanism." if primary in sc else
        f"The precedent's primary mechanism is {E.channels()[primary]['label']}, which this story does not involve.")
    extra = ev_all - sc
    if extra and mech > 0:
        notes["mechanism"]["contradicts"].append("The precedent also involved: " + ", ".join(E.channels()[c]["label"] for c in sorted(extra)) + ".")

    # exposure
    role = ev["companies"][study["ticker"]]["role"]
    if same:
        expo = 1.0 if role == "direct" else 0.6
        notes["exposure"]["supports"].append("Same company" + ("." if role == "direct" else ", but the precedent exposure was indirect."))
    else:
        own = {x["channel"] for x in E.companies()[ticker]["exposures"]}
        share = len(own & ev_all) / len(ev_all) if ev_all else 0.0
        expo = 0.3 + 0.4 * share
        notes["exposure"]["contradicts"].append(f"Different company ({study['ticker']}); used as a peer comparison.")
        if share:
            notes["exposure"]["supports"].append(f"{ticker} has documented exposure to {int(share * len(ev_all))} of the precedent's mechanisms.")

    # macro (rates, volatility) and regime (prices, FX, energy) from the company-specific point-in-time regime
    then = study.get("regime_company") or study.get("regime") or {}
    macro, mnotes = _closeness(now_regime, then, {k: v for k, v in MACRO_SCALE.items() if k in now_regime})
    reg, rnotes = _closeness(now_regime, then, {k: v for k, v in REGIME_SCALE.items() if k in now_regime})
    notes["macro"]["contradicts"] += [n + "." for n in mnotes[:2]]
    notes["regime"]["contradicts"] += [n + "." for n in rnotes[:2]]
    if macro is not None and macro >= 0.7:
        notes["macro"]["supports"].append("Rates and volatility were similar.")
    if reg is not None and reg >= 0.7:
        notes["regime"]["supports"].append("Equity, sector, currency and energy trends were similar.")

    # political / geopolitical
    story_geo = {g for c in sc for g in CHANNEL_GEO.get(c, [])}
    ev_geo = set(meta.get("geopolitics") or []) - {"none"}
    ev_pol = set(meta.get("political") or []) - {"none"}
    if not story_geo and not ev_geo:
        pol = None
    else:
        pol = 0.7 * _jaccard(story_geo, ev_geo) + 0.3 * _jaccard(set(CURRENT_POLITICAL), ev_pol)
        if story_geo & ev_geo:
            notes["political"]["supports"].append("Same geopolitical setting: " + ", ".join(sorted(story_geo & ev_geo)).replace("_", " ") + ".")
        if ev_pol and not (set(CURRENT_POLITICAL) & ev_pol):
            notes["political"]["contradicts"].append("A different US administration was in office at the time of the precedent.")
        if ev_geo - story_geo:
            notes["political"]["contradicts"].append("The precedent's setting also involved " + ", ".join(sorted(ev_geo - story_geo)).replace("_", " ") + ".")

    # magnitude
    lvl = _levels(story_importance)
    order = {"low": 0, "medium": 1, "high": 2}
    mag = None if lvl is None else 1.0 - abs(order[lvl] - order[meta["magnitude"]["level"]]) / 2
    if mag is not None:
        (notes["magnitude"]["supports"] if mag >= 0.75 else notes["magnitude"]["contradicts"]).append(
            f"Precedent size was {meta['magnitude']['level']} ({meta['magnitude']['basis']}); this story's importance is {lvl}.")
    return {"values": {"mechanism": mech, "exposure": expo, "macro": macro, "regime": reg, "political": pol, "magnitude": mag},
            "notes": notes, "primary_shared": primary in sc}


def combine(values: dict, weights: dict) -> float:
    used = {d: w for d, w in weights.items() if values.get(d) is not None}
    tot = sum(used.values())
    return sum(values[d] * w for d, w in used.items()) / tot if tot else 0.0


def classify(score: float, shares_mechanism: bool, primary_shared: bool, eligible: bool, stable: bool) -> str:
    if not shares_mechanism:
        return "insufficient"
    if score >= 0.65 and primary_shared and eligible and stable:
        return "strong"
    if score >= 0.50 and eligible:
        return "moderate"
    if score >= 0.35:
        return "weak"
    return "insufficient"


def _eligible(study: dict) -> bool:
    ev_meta = EM.meta()[study["event_id"]]
    return ev_meta["evidence_quality"] in ("A", "B") and bool(E.abnormal_values([study], "d1"))


def rank(ticker: str, story_channels: list[str], studies: list[dict], now_regime: dict,
         story_importance: float | None = None, limit: int = 3) -> dict:
    """Scored candidates with parts, evidence for and against, and sensitivity to the weighting scheme."""
    sc = set(story_channels)
    if not sc:
        return {"matches": [], "insufficient": 0, "schemes": list(ALT_SCHEMES)}
    cands = []
    for s in studies:
        meta = EM.meta()[s["event_id"]]
        ev_all = {meta["mechanism"], *(meta.get("secondary") or []), *s["channels"]}
        if not (sc & ev_all):
            continue
        d = dimensions(ticker, story_channels, s, now_regime, story_importance)
        cands.append({"study": s, "dim": d, "score": combine(d["values"], WEIGHTS[ticker]),
                      "alt": {k: combine(d["values"], w) for k, w in ALT_SCHEMES.items()}})
    # one entry per event: the best-scoring observation of it
    best: dict[str, dict] = {}
    for c in cands:
        eid = c["study"]["event_id"]
        if eid not in best or c["score"] > best[eid]["score"]:
            best[eid] = c
    ordered = sorted(best.values(), key=lambda c: -c["score"])
    base_rank = {c["study"]["event_id"]: i for i, c in enumerate(ordered)}
    alt_rank = {}
    for k in ALT_SCHEMES:
        for i, c in enumerate(sorted(best.values(), key=lambda c: -c["alt"][k])):
            alt_rank.setdefault(c["study"]["event_id"], {})[k] = i
    out, insufficient = [], 0
    for c in ordered:
        eid = c["study"]["event_id"]
        ranks = alt_rank[eid]
        stable = all(r < max(limit, 3) for r in ranks.values())
        label = classify(c["score"], True, c["dim"]["primary_shared"], _eligible(c["study"]), stable)
        if label == "insufficient":
            insufficient += 1
            continue
        c.update(label=label, ranks={"base": base_rank[eid] + 1, **{k: v + 1 for k, v in ranks.items()}}, stable=stable)
        out.append(c)
    return {"matches": out, "insufficient": insufficient, "schemes": list(ALT_SCHEMES)}


def explain(c: dict, ticker: str) -> dict:
    """The JSON block attached to each analogue."""
    vals = {k: (round(v, 2) if v is not None else None) for k, v in c["dim"]["values"].items()}
    w = WEIGHTS[ticker]
    used = {d: w[d] for d in w if c["dim"]["values"].get(d) is not None}
    tot = sum(used.values())
    return {
        "score": round(c["score"], 2), "strength": c["label"], "parts": vals,
        "overall": round(c["score"], 2),
        "weights_used": {d: round(x / tot, 3) for d, x in used.items()},
        "dimensions_not_available": [d for d in DIMENSIONS if c["dim"]["values"].get(d) is None],
        "supporting": [n for d in DIMENSIONS for n in c["dim"]["notes"][d]["supports"]],
        "contradicting": [n for d in DIMENSIONS for n in c["dim"]["notes"][d]["contradicts"]],
        "sensitivity": {"ranks": c["ranks"], "stable_under_alternative_weights": c["stable"],
                        "alternative_scores": {k: round(v, 2) for k, v in c["alt"].items()}},
        "method": ("Weighted similarity over mechanism, exposure, macro, regime, political setting and size, using company-specific "
                   "weights. A heuristic index, not a probability and not statistically calibrated."),
    }
