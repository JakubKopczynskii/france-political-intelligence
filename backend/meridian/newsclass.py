"""Deterministic classification of a news story and the current-situation summary per company (rules-v1).

Linguistic sentiment (how the words read) and financial direction (what the news likely means for the company's value) are
computed separately and can disagree. Nothing here is a language-model output, and the rules are a closed vocabulary in
research/news_taxonomy.yaml, so every label can be reproduced and later evaluated.

Not assessed (no data held): market surprise against consensus, whether a story was priced in, trading volume, a scheduled
catalyst calendar. Those fields say so rather than guessing.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from meridian import equity as E
from meridian import newsseq as N

VERSION = "rules-v1"
RELIEF_MECHANISMS = {"tariffs", "us_china_trade", "export_controls", "ev_policy", "antitrust_regulation"}
RELIEF_WORDS = {"delay", "delays", "delayed", "pause", "paused", "pauses", "exempt", "exempts", "exemption", "ease", "eases", "easing",
                "lift", "lifts", "lifted", "rescind", "rescinds", "rescinded", "waive", "waives", "reduce", "reduces", "cut", "cuts"}
INVEST_WORDS = ("invest", "capex", "capital expenditure", "spending plan", "build new", "new plant", "new factory")
HORIZON = {"guidance_earnings": "short", "supply_chain": "short", "taiwan_supply": "short", "china_manufacturing": "short",
           "semiconductor_shortage": "short", "export_controls": "medium", "tariffs": "medium", "us_china_trade": "medium",
           "china_demand": "medium", "ai_capex": "medium", "product_cycle": "medium", "antitrust_regulation": "long",
           "ev_policy": "long", "corporate_governance": "short", "rates_valuation": "medium", "consumer_demand": "medium"}
# When a story touches several channels the primary one is the event type (what happened) before the driver (why it matters),
# the same convention the event catalogue uses for its primary mechanism.
MECH_PRIORITY = ["guidance_earnings", "corporate_governance", "product_cycle", "export_controls", "antitrust_regulation", "ev_policy", "tariffs",
                 "us_china_trade", "taiwan_supply", "china_manufacturing", "semiconductor_shortage", "ai_capex", "china_demand",
                 "rates_valuation", "fx", "energy_costs", "consumer_demand"]
# category -> typical financial effects (what a reader should consider), as (effect, direction, horizon).
EFFECTS = {
    "export_control_tightening": [("Lost or delayed sales in the restricted market", "bearish", "short"), ("Pressure on guidance and inventory", "bearish", "medium")],
    "export_control_easing": [("Sales in the restricted market can resume", "bullish", "short"), ("Policy may reverse again", "uncertain", "medium")],
    "tariff_escalation": [("Higher costs or prices, margin pressure", "bearish", "short"), ("Weaker demand in affected markets", "bearish", "medium")],
    "tariff_relief": [("Lower cost pressure, better margin outlook", "bullish", "short"), ("Relief may be temporary", "uncertain", "medium")],
    "guidance_cut": [("Lower expected earnings", "bearish", "short"), ("Analyst estimate cuts likely to follow", "bearish", "short")],
    "guidance_raise": [("Higher expected earnings", "bullish", "short"), ("Expectations for the next quarter rise", "uncertain", "medium")],
    "regulatory_action": [("Fines or required business changes", "bearish", "medium"), ("Revenue-model and margin risk", "bearish", "long")],
    "regulatory_ruling": [("Outcome has both gains and costs", "uncertain", "medium")],
    "ev_policy_change": [("Demand and compliance cost shift for electric and combustion models", "uncertain", "long")],
    "supply_disruption": [("Output or delivery delays", "bearish", "short"), ("Possible catch-up later", "uncertain", "medium")],
    "china_demand_pressure": [("Weaker sales in China", "bearish", "medium")],
    "ai_demand_shock": [("Questions over future AI hardware demand", "bearish", "medium")],
    "product_launch": [("Upgrade-cycle expectations change", "uncertain", "medium")],
    "governance_change": [("Leadership uncertainty or continuity", "uncertain", "short")],
}


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z][a-z'\-]+", text.lower())


def _hits(text: str, vocab: list[str]) -> int:
    low = text.lower()
    n = 0
    for w in vocab:
        w = str(w).lower()
        n += len(re.findall(rf"(?<![a-z]){re.escape(w)}(?![a-z])", low))
    return n


def linguistic_sentiment(text: str) -> dict:
    tx = N.taxonomy()["situation_words"]
    pos, neg = _hits(text, tx["positive_words"]), _hits(text, tx["negative_words"])
    label = "mixed" if pos and neg and min(pos, neg) / max(pos, neg) >= 0.5 else "positive" if pos > neg else "negative" if neg > pos else "neutral"
    return {"label": label, "positive_hits": pos, "negative_hits": neg,
            "note": "Reads the words only. It says nothing about what the news means for the share price."}


def story_direction(text: str, mechanism: str) -> tuple[str, dict]:
    dw = N.taxonomy()["direction_words"]
    low = text.lower()
    adv = _hits(text, dw["adverse"])
    fav = _hits(text, dw["favourable"])
    if mechanism in RELIEF_MECHANISMS:      # for restrictions, delay/pause/exempt/cut mean relief, not harm
        relief = sum(len(re.findall(rf"(?<![a-z]){w}(?![a-z])", low)) for w in RELIEF_WORDS)
        moved = min(relief, adv)
        adv, fav = adv - moved, fav + moved
    basis = {"adverse_hits": adv, "favourable_hits": fav}
    if adv and fav:
        return "uncertain", {**basis, "reason": "both adverse and favourable wording"}
    if adv:
        return "adverse", basis
    if fav:
        return "favourable", basis
    return "uncertain", {**basis, "reason": "no direction wording"}


def evidence_kind(story: dict) -> dict:
    official = story.get("source_kind") == "official"
    n_pub = 1 + len(story.get("also_reported_by", []))
    text = f"{story.get('title', '')} {story.get('summary') or ''}".lower()
    analyst = any(w in text for w in ("analyst", "analysts say", "expects", "forecast", "could ", "may "))
    if official:
        kind = "confirmed_fact"
        note = "Official release (the fact that it was announced; its effects are not confirmed)."
    elif analyst:
        kind = "analyst_interpretation"
        note = "Wording suggests opinion or expectation."
    else:
        kind = "reported_claim"
        note = f"Reported by {n_pub} publisher(s); not independently confirmed here."
    return {"kind": kind, "note": note, "ai_summary_is_model_generated": bool(story.get("ai_summary"))}


def classify(text: str, story: dict, rel: list[dict], imp: dict) -> dict:
    """Classification of one story. `rel` is the relevance list from coverage.relevance, `imp` the importance block."""
    out = {"version": VERSION, "taxonomy": N.taxonomy()["version"], "companies": []}
    out["linguistic_sentiment"] = linguistic_sentiment(text)
    tx = N.taxonomy()["situation_words"]
    out["situation_tags"] = [k for k in ("competitor", "supply_chain", "regulatory", "political", "announcement") if _hits(text, tx[k])]
    out["evidence"] = evidence_kind(story)
    out["market_surprise"] = {"status": "not_assessed", "note": "No consensus or options data is held, so surprise cannot be measured."}
    out["already_known"] = {"status": "unknown", "note": "Whether the market had already priced this in is not measurable here."}
    invest = any(w in text.lower() for w in INVEST_WORDS)
    for r in rel:
        t = r["ticker"]
        # primary mechanism = the story channel with the strongest declared exposure for this company
        exp = {x["channel"]: x for x in E.companies()[t]["exposures"]}
        chans = sorted(r["channels"], key=lambda c: (MECH_PRIORITY.index(c) if c in MECH_PRIORITY else 99,
                                                      -(3 if exp.get(c, {}).get("confidence") == "high" else 2 if exp.get(c, {}).get("confidence") == "medium" else 1)))
        mech = chans[0] if chans else None
        direction, basis = story_direction(text, mech or "")
        cat = N.category_of(mech, direction) if mech else None
        if cat is None and mech and direction == "uncertain":
            cat = None     # mechanism known, direction not: matched at mechanism level
        fin = "bearish" if direction == "adverse" else "bullish" if direction == "favourable" else "uncertain"
        seg = N.taxonomy()["segments"].get(t, {})
        segments = sorted({s for c in r["channels"] for s in seg.get(c, [])})
        effects = [{"effect": e, "direction": d, "horizon": h} for e, d, h in EFFECTS.get(cat or "", [])] if cat else []
        if invest:
            effects += [{"effect": "Higher near-term spending reduces free cash flow", "direction": "bearish", "horizon": "short"},
                        {"effect": "Added capacity or product investment can raise future revenue", "direction": "bullish", "horizon": "long"}]
        conflicting = len({e["direction"] for e in effects} & {"bullish", "bearish"}) == 2
        mag = "high" if imp["score"] >= 60 and r["score"] >= 0.6 else "medium" if imp["score"] >= 35 else "low"
        out["companies"].append({
            "ticker": t, "relevance": r["score"], "mentioned": r["mentioned"], "mechanism": mech, "mechanisms": r["channels"],
            "direction_evidence": basis, "story_direction": direction, "category": cat,
            "category_label": N.categories()[cat]["label"] if cat else None,
            "category_confidence": ("medium" if direction != "uncertain" and r["mentioned"] else "low") if cat else "none",
            "financial_direction": fin, "financial_magnitude": mag, "affected_segments": segments,
            "time_horizon": HORIZON.get(mech or "", "medium"), "effects": effects, "conflicting_effects": conflicting,
            "classification_confidence": "medium" if cat and direction != "uncertain" and r["mentioned"] else "low",
            "sentiment_vs_financial": ("diverge" if (out["linguistic_sentiment"]["label"] == "positive" and fin == "bearish")
                                       or (out["linguistic_sentiment"]["label"] == "negative" and fin == "bullish") else "consistent_or_unclear")})
    return out


def annotate_novelty(stories: list[dict]) -> None:
    """New / continuation / repeat against earlier stories in the same feed (the only history held). Modifies in place."""
    ordered = sorted(stories, key=lambda s: s["published_at"])
    seen: list[tuple[set, dict, datetime]] = []
    for s in ordered:
        toks = set(w for w in _words(s["title"]) if len(w) > 3)
        when = datetime.fromisoformat(s["published_at"])
        status, basis = "new", "No similar earlier story in the collected feed."
        for t2, s2, w2 in seen:
            jac = len(toks & t2) / len(toks | t2) if toks | t2 else 0
            same_co = {r["ticker"] for r in s["relevance"]} & {r["ticker"] for r in s2["relevance"]}
            if jac >= 0.5 and same_co:
                status, basis = "repeat", f"Title closely matches earlier story {s2['id']}."
                break
            c1 = {c["category"] for c in s["classification"]["companies"] if c["category"]}
            c2 = {c["category"] for c in s2["classification"]["companies"] if c["category"]}
            if same_co and c1 & c2 and abs((when - w2).total_seconds()) <= 72 * 3600:
                status, basis = "continuation", f"Same development type as earlier story {s2['id']} within 72 hours."
        seen.append((toks, s, when))
        s["classification"]["novelty"] = {"status": status, "basis": basis}
        if status == "repeat":
            s["classification"]["already_known"] = {"status": "possibly_known", "note": "A near-identical story was already in the feed."}


def market_reaction(ticker: str) -> dict:
    co = E.companies()[ticker]
    px = E.prices(co["series"])
    bm = E.prices(co["benchmarks"]["primary"]).reindex(px.index, method="ffill")
    r = px.pct_change().dropna()
    out = {"as_of": px.index[-1].date().isoformat(), "benchmark": co["benchmarks"]["primary"], "volume": {"status": "not_collected", "note": "Trading volume is not held."}}
    for k, n in (("1d", 1), ("5d", 5), ("20d", 20)):
        if len(px) > n:
            s = px.iloc[-1] / px.iloc[-1 - n] - 1
            b = bm.iloc[-1] / bm.iloc[-1 - n] - 1
            out[k] = {"stock_pct": E._pct(s), "benchmark_pct": E._pct(b), "excess_pct": E._pct(s - b)}
    v20, v250 = r.iloc[-20:].std() * np.sqrt(252), r.iloc[-250:].std() * np.sqrt(252)
    out["volatility"] = {"realised_20d_annualised_pct": E._pct(v20), "realised_1y_annualised_pct": E._pct(v250),
                         "ratio": round(float(v20 / v250), 2) if v250 else None,
                         "reading": "elevated" if v250 and v20 / v250 > 1.3 else "subdued" if v250 and v20 / v250 < 0.7 else "normal"}
    return out


def situation(ticker: str, stories: list[dict], now: datetime, bigcycle: dict | None = None) -> dict:
    mine = [s for s in stories if any(r["ticker"] == ticker for r in s["relevance"])]
    mine.sort(key=lambda s: -s["importance"]["score"])

    def item(s: dict) -> dict:
        c = next(x for x in s["classification"]["companies"] if x["ticker"] == ticker)
        return {"id": s["id"], "title": s["title"], "url": s["url"], "publisher": s["publisher"], "published_at": s["published_at"],
                "available_at": s.get("available_at"), "importance": s["importance"]["score"], "relevance": c["relevance"],
                "sentiment": s["classification"]["linguistic_sentiment"]["label"], "financial_direction": c["financial_direction"],
                "category": c["category"], "novelty": s["classification"].get("novelty", {}).get("status"),
                "evidence_kind": s["classification"]["evidence"]["kind"], "classification_confidence": c["classification_confidence"],
                "tags": s["classification"]["situation_tags"]}

    items = [item(s) for s in mine]
    cutoff7, cutoff14 = now - timedelta(days=7), now - timedelta(days=14)
    pub = [datetime.fromisoformat(i["published_at"]) for i in items]
    last7 = sum(1 for p in pub if p >= cutoff7)
    prev7 = sum(1 for p in pub if cutoff14 <= p < cutoff7)
    span = (now - min(pub)).days if pub else 0
    volume = {"last_7d": last7, "previous_7d": prev7, "history_days_available": span,
              "reading": ("insufficient history" if span < 14 else "elevated" if last7 > 2 * max(prev7, 1) else "quiet" if last7 * 2 < prev7 else "normal"),
              "note": "Counts collected stories only; the feed history is short, so 'unusual' cannot be judged until two weeks are held."}
    dims = []
    if bigcycle:
        want = {d for i in mine[:5] for d in i.get("bigcycle_dimensions", [])}
        dims = [{"id": d["id"], "label": d["label"], "interpretation": d["interpretation"].get(ticker)} for d in bigcycle["dimensions"] if d["id"] in want]
    return {"ticker": ticker, "as_of": now.isoformat(timespec="seconds"),
            "top_developments": items[:6],
            "counts": {"stories": len(items),
                       "financial_direction": {k: sum(1 for i in items if i["financial_direction"] == k) for k in ("bullish", "bearish", "uncertain", "neutral")},
                       "linguistic_sentiment": {k: sum(1 for i in items if i["sentiment"] == k) for k in ("positive", "negative", "mixed", "neutral")},
                       "new": sum(1 for i in items if i["novelty"] == "new"), "repeats": sum(1 for i in items if i["novelty"] == "repeat")},
            "risks": [i for i in items if i["financial_direction"] == "bearish"][:4],
            "opportunities": [i for i in items if i["financial_direction"] == "bullish"][:4],
            "announcements": [i for i in items if "announcement" in i["tags"]][:4],
            "regulatory_political": [i for i in items if {"regulatory", "political"} & set(i["tags"])][:4],
            "competitors": [i for i in items if "competitor" in i["tags"]][:3],
            "supply_chain": [i for i in items if "supply_chain" in i["tags"]][:3],
            "news_volume": volume, "market": market_reaction(ticker),
            "scheduled_catalysts": {"status": "not_collected", "note": "No verified calendar of earnings dates or regulatory deadlines is held."},
            "macro_geopolitical": dims,
            "kinds_of_statement": ["confirmed_fact", "reported_claim", "analyst_interpretation", "model_hypothesis", "predicted_development"]}


# ------------------------------------------------------------------ company brief

BRIEF_VERSION = "brief-v1"
MIN_STORIES_FOR_TILT = 3
NOVELTY_WEIGHT = {"new": 1.0, "continuation": 0.5, "repeat": 0.0}
CONFIDENCE_WEIGHT = {"high": 1.0, "medium": 2 / 3, "low": 1 / 3}
DIRECTION_VALUE = {"bullish": 1.0, "bearish": -1.0, "neutral": 0.0}


def tilt(items: list[dict]) -> dict:
    """Aggregate expected financial direction. Documented, inspectable, not a score.

    weight = company relevance x importance/100 x novelty (new 1, continuation 0.5, repeat 0) x classification confidence
    (high 1, medium 2/3, low 1/3: equal steps on the ordinal scale). Repeats therefore carry no weight, so one event reported
    many times cannot dominate. Stories whose direction is "uncertain" carry weight in the uncertain share but no direction.
    Label: needs at least 3 weighted stories; "uncertain" when under half the weight has a direction; "mixed" when both
    bullish and bearish each hold at least a quarter of the directional weight; otherwise the larger side.
    """
    rows = []
    for i in items:
        w = i["relevance"] * (i["importance"] / 100) * NOVELTY_WEIGHT.get(i.get("novelty") or "new", 1.0) * CONFIDENCE_WEIGHT.get(i["classification_confidence"], 1 / 3)
        rows.append({"id": i["id"], "title": i["title"], "direction": i["financial_direction"], "weight": round(w, 3),
                     "novelty": i.get("novelty"), "confidence": i["classification_confidence"]})
    counted = [r for r in rows if r["weight"] > 0]
    total = sum(r["weight"] for r in counted)
    by = {k: round(sum(r["weight"] for r in counted if r["direction"] == k), 3) for k in ("bullish", "bearish", "neutral", "uncertain")}
    directional = by["bullish"] + by["bearish"] + by["neutral"]
    out = {"method": tilt.__doc__.strip(), "stories_counted": len(counted), "stories_total": len(rows), "weight_by_direction": by, "rows": rows}
    if len(counted) < MIN_STORIES_FOR_TILT or total == 0:
        return {**out, "label": "insufficient_evidence", "reading": f"Only {len(counted)} non-repeat stories: too few to summarise."}
    if directional / total < 0.5:
        label = "uncertain"
    elif by["bullish"] >= 0.25 * directional and by["bearish"] >= 0.25 * directional:
        label = "mixed"
    elif by["bullish"] > by["bearish"] and by["bullish"] > by["neutral"]:
        label = "bullish"
    elif by["bearish"] > by["bullish"] and by["bearish"] > by["neutral"]:
        label = "bearish"
    else:
        label = "neutral"
    return {**out, "label": label, "directional_share": round(directional / total, 2)}


def tone(items: list[dict]) -> dict:
    counted = [i for i in items if i.get("novelty") != "repeat"]
    c = {k: sum(1 for i in counted if i["sentiment"] == k) for k in ("positive", "neutral", "negative", "mixed")}
    if len(counted) < MIN_STORIES_FOR_TILT:
        return {"label": "insufficient_evidence", "counts": c, "stories": len(counted)}
    pos, neg = c["positive"] + 0.5 * c["mixed"], c["negative"] + 0.5 * c["mixed"]
    label = "mixed" if pos and neg and min(pos, neg) >= 0.4 * max(pos, neg) else "positive" if pos > neg else "negative" if neg > pos else "neutral"
    return {"label": label, "counts": c, "stories": len(counted)}


def brief(ticker: str, sit: dict, stories: list[dict], now: datetime) -> dict:
    """Executive brief for one company, built only from the classified stories and the market snapshot."""
    from meridian import equity as E
    name = E.companies()[ticker]["name"]
    items = [i for i in sit["top_developments"]]          # already importance-ordered
    mine = [s for s in stories if any(r["ticker"] == ticker for r in s["relevance"])]
    rows = []
    for s in mine:
        c = next(x for x in s["classification"]["companies"] if x["ticker"] == ticker)
        rows.append({"id": s["id"], "title": s["title"], "url": s["url"], "publisher": s["publisher"], "published_at": s["published_at"],
                     "importance": s["importance"]["score"], "relevance": c["relevance"], "sentiment": s["classification"]["linguistic_sentiment"]["label"],
                     "financial_direction": c["financial_direction"], "novelty": s["classification"].get("novelty", {}).get("status"),
                     "classification_confidence": c["classification_confidence"], "mechanism": c["mechanism"], "segments": c["affected_segments"],
                     "why": None, "magnitude": c["financial_magnitude"], "category_label": c["category_label"]})
    t, tn = tilt(rows), tone(rows)
    # materiality = relevance x importance, repeats and weakly linked stories excluded
    key = [r for r in rows if r.get("novelty") != "repeat" and r["relevance"] >= 0.5]
    if len(key) < 3:      # thin feed: admit moderately linked stories (relevance 0.3+) rather than show nothing
        key += [r for r in rows if r.get("novelty") != "repeat" and 0.3 <= r["relevance"] < 0.5]
    key.sort(key=lambda r: -(r["relevance"] * r["importance"]))
    top3 = key[:3]
    chans = E.channels()
    topics: dict[str, int] = {}
    for r in key:
        if r["mechanism"]:
            topics[r["mechanism"]] = topics.get(r["mechanism"], 0) + 1
    lead = sorted(topics, key=lambda m: -topics[m])[:2]
    lead_l = [(l[0].lower() + l[1:]) if l[1:2].islower() else l for l in (chans[m]["label"] for m in lead)]
    labels = {"bullish": "Constructive", "bearish": "Cautious", "mixed": "Mixed", "uncertain": "Unclear", "neutral": "Neutral", "insufficient_evidence": "Insufficient evidence"}
    label = labels[t["label"]]
    if t["label"] == "insufficient_evidence" or not key:
        label = labels["insufficient_evidence"]
        summary = f"{name}: {label.lower()}. The current feed holds {len(rows)} linked stor{'y' if len(rows) == 1 else 'ies'}, too few new ones to summarise the situation."
        why = "A summary needs at least three non-repeat stories with a documented link to the company."
    else:
        d = t["weight_by_direction"]
        summary = (f"{name}: {label.lower()} outlook. News flow centres on {' and '.join(lead_l) if lead_l else 'company developments'}; "
                   f"the expected financial direction is {'unclear because the stories point both ways or cannot be read' if t['label'] in ('mixed', 'uncertain') else t['label']} "
                   f"({t['stories_counted']} non-repeat stories).")
        seg = next((s for r in key[:3] for s in r["segments"]), None)
        top_mech = chans[lead[0]]["label"] if lead else None
        why = (f"{top_mech} is the main channel in current coverage" + (f", and it bears on {seg}" if seg else "") + ". "
               "Expected direction is read from the story's mechanism, not from its wording.") if top_mech else "Linked through direct company coverage."
    mk = sit["market"]
    return {"ticker": ticker, "name": name, "version": BRIEF_VERSION, "as_of": sit["as_of"], "situation_label": label,
            "summary": summary, "why": why, "tone": tn, "financial_tilt": t,
            "top3": top3, "news_flow": sit["news_volume"], "risks": sit["risks"][:2], "opportunities": sit["opportunities"][:2],
            "market": {"as_of": mk["as_of"], "benchmark": mk["benchmark"], "1d": mk.get("1d"), "5d": mk.get("5d"), "20d": mk.get("20d"), "volatility": mk["volatility"],
                       "note": "Observed price moves against the benchmark. They include everything else that happened and are not attributed to any one story."},
            "stories": len(rows)}
