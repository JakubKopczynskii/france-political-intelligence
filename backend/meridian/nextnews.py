"""Next-News Probability Engine: what is likely to be REPORTED next, as an auditable, versioned forecast.

Method (nextnews-km-jeffreys-v1, a transparent historical-frequency baseline; no complex model has beaten it):
  1. Classify the story (newsclass) into a taxonomy category per company (mechanism + direction).
  2. Find earlier catalogued triggers of the same category (own company, or pooled where the mechanism is comparable),
     one per independence cluster.
  3. For each candidate follow-up category and window, estimate P(catalogued follow-up within window) with Kaplan-Meier
     (censoring handled) and Jeffreys smoothing, rounded to 5 points. Fewer than 5 independent triggers: no estimate.
  4. Also report the unconditional rate (any trigger) so the value of knowing the trigger is visible.
  5. Mutually exclusive scenarios (first catalogued follow-up, or none) are one forecast whose probabilities sum to 1;
     overlapping developments are separate binary forecasts and are never added together.
  6. Market impact is a separate model: P(reaction | development) from the event studies. It is never multiplied into the
     probability of the development, and an event is not the same as market surprise.

What is predicted is a REPORTED / CATALOGUED development, not the underlying real-world event. The probability that the
underlying event occurs is not estimated.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from meridian import equity as E
from meridian import events_meta as EM
from meridian import ledger as L
from meridian import newsseq as N

MODEL_NAME = "next_news"
MODEL_VERSION = "nextnews-km-jeffreys-v1"
CONFIG = {"taxonomy": "taxonomy-v1", "method": "kaplan-meier + jeffreys(0.5)", "min_independent_triggers": N.MIN_TRIGGERS,
          "provisional_triggers": N.PROVISIONAL_TRIGGERS, "windows_days": {k: v for k, v in N.WINDOWS_DAYS.items() if k in N.SUPPORTED_WINDOWS},
          "rounding": 0.05, "sequence_poolable": sorted(N.SEQUENCE_POOLABLE), "max_predictions_per_story_company": 6,
          "min_importance": 35, "min_relevance": 0.5, "scenario_window": "90d", "market_neutral_band_sd": 0.5}
CAVEAT = ("Predicts a development being REPORTED (and present in the verified catalogue for history), not the underlying event. "
          "Probability of the underlying event is not estimated.")


def register(ledger: L.Ledger, now: datetime | None = None) -> dict:
    return ledger.register_model(MODEL_NAME, MODEL_VERSION, CONFIG,
                                 "Historical-frequency baseline over the verified event catalogue (Kaplan-Meier, Jeffreys smoothing).", now)


# ------------------------------------------------------------------ market impact (separate model)

def market_impact(ticker: str, category: str, studies: list[dict], noise_sd: float | None) -> dict:
    cats = N.categories()
    mech_set = {o["mechanism"] for o in N.observations() if o["category"] == category}
    pooled = bool(mech_set & N.SEQUENCE_POOLABLE)
    by_key = {(o["event_id"], o["ticker"]): o for o in N.observations()}
    rel = [s for s in studies if by_key.get((s["event_id"], s["ticker"]), {}).get("category") == category]
    own = [s for s in rel if s["ticker"] == ticker]
    use, basis = (own, "own") if EM.effective_n(own) >= N.MIN_TRIGGERS else ((rel, "pooled") if pooled and EM.effective_n(rel) >= N.MIN_TRIGGERS else (own, "insufficient"))
    out = {"category": category, "label": cats[category]["label"], "basis": basis, "raw_observations": len(use),
           "effective_independent": EM.effective_n(use),
           "separate_from_occurrence": "P(reaction | development) is not combined with P(development): a development can occur and still not surprise the market.",
           "no_price_target": True}
    if basis == "insufficient":
        out["status"] = "insufficient"
        out["descriptive"] = {"events": [{"event_id": s["event_id"], "abnormal_d1_pct": (E.abnormal_values([s], "d1") or [None])[0]} for s in own]}
        return out
    vals = EM.cluster_means(use, "d1")
    band = (noise_sd or 1.0) * 0.5
    k_pos, k_neg = sum(v > band for v in vals), sum(v < -band for v in vals)
    k_neu = len(vals) - k_pos - k_neg
    n = len(vals)
    out.update({"status": "experimental", "horizon": "d1",
                "neutral_band_pp": round(band, 2),
                "p_positive": round((k_pos + 1) / (n + 3), 2), "p_negative": round((k_neg + 1) / (n + 3), 2), "p_neutral": round((k_neu + 1) / (n + 3), 2),
                "abnormal_d1_pct": {"median": round(float(np.median(vals)), 2), "p25": round(float(np.percentile(vals, 25)), 2),
                                    "p75": round(float(np.percentile(vals, 75)), 2), "n_clusters": n},
                "abnormal_c30_pct": (lambda v: {"median": round(float(np.median(v)), 2), "n_clusters": len(v)} if len(v) >= 3 else None)(EM.cluster_means(use, "c30")),
                "ci90_mean_d1": EM.cluster_bootstrap_ci(vals)})
    post = [s["volatility"] for s in use if s["volatility"].get("pre_60d_annualised") and s["volatility"].get("post_60d_annualised")]
    out["volatility_ratio_post_pre"] = round(float(np.median([v["post_60d_annualised"] / v["pre_60d_annualised"] for v in post])), 2) if len(post) >= 3 else None
    ex = [EM.meta()[s["event_id"]]["expectations"]["status"] for s in use]
    out["expectation_mix"] = {k: ex.count(k) for k in dict.fromkeys(ex)}
    out["assumptions"] = ["Past reactions to this category, measured against the company's primary benchmark.",
                          "Neutral means within half the normal one-day abnormal-return noise.",
                          "Probabilities use Laplace smoothing over independent clusters; small samples."]
    return out


# ------------------------------------------------------------------ prediction generation

def _target_candidates(ticker: str, trig_cat: str | None, trig_mech: str | None, pooled: bool) -> list[str]:
    """Categories that followed this kind of trigger at least once within 180 days (plus repetition of the trigger itself)."""
    found: set[str] = set()
    for t in N._triggers(ticker, trig_cat, trig_mech, pooled):
        for o in N.observations():
            if o["ticker"] == t["ticker"] and t["date"] < o["date"] <= t["date"] + pd.Timedelta(days=180) and o["cluster"] != t["cluster"]:
                found.add(o["category"])
    if trig_cat:
        found.add(trig_cat)
    return sorted(c for c in found if c)


def _explain(est: dict, base: dict, trigger_label: str, target_label: str, window: str, pooled: bool) -> str:
    p = N.round_probability(est["probability"])
    scope = "across the three companies (the mechanism is comparable)" if pooled else "for this company"
    s = (f"In {est['n_informative']} earlier independent episodes of '{trigger_label}' {scope}, a catalogued '{target_label}' development followed "
         f"within {window} in {est['n_events_in_window']}. After smoothing for the small sample this gives about {int(round(p * 100))}%.")
    if "probability" in base:
        s += f" For comparison, after any catalogued event the rate is about {int(round(N.round_probability(base['probability']) * 100))}%."
    return s


def predict_for_company(story: dict, comp: dict, studies: list[dict], baselines: dict, now: datetime) -> dict:
    t = comp["ticker"]
    trig_cat, trig_mech = comp["category"], comp["mechanism"]
    trigger = {"story_id": story["id"], "category": trig_cat, "mechanism": trig_mech, "direction": comp["story_direction"]}
    if not trig_mech:
        return {"ticker": t, "trigger": trigger, "status": "no_reliable_estimate", "reason": "No company mechanism could be assigned to this story.", "predictions": []}
    use_cat = trig_cat if trig_cat else None
    tl = N.categories()[trig_cat]["label"] if trig_cat else f"{E.channels()[trig_mech]['label']} (direction unclear)"
    own = N._triggers(t, use_cat, None if use_cat else trig_mech, False)
    pooled = False
    if EM.effective_n([{"event_id": o["event_id"]} for o in own]) < N.MIN_TRIGGERS and trig_mech in N.SEQUENCE_POOLABLE:
        own, pooled = N._triggers(t, use_cat, None if use_cat else trig_mech, True), True
    n_trig = len({o["cluster"] for o in own})
    base_out = {"ticker": t, "trigger": trigger, "trigger_label": tl, "n_independent_triggers": n_trig, "pooled": pooled,
                "model_version": MODEL_VERSION, "caveat": CAVEAT, "predictions": [], "scenario_set": None}
    if n_trig < N.MIN_TRIGGERS:
        return {**base_out, "status": "no_reliable_estimate",
                "reason": f"Only {n_trig} independent earlier episode(s) of this kind are in the verified catalogue; at least {N.MIN_TRIGGERS} are needed for any estimate."
                          + ("" if trig_mech in N.SEQUENCE_POOLABLE else " Pooling across companies is not used for this mechanism.")}
    targets = _target_candidates(t, use_cat, None if use_cat else trig_mech, pooled)
    noise = None
    try:
        h = baselines[t]["horizons"]["d1"]["abnormal_no_drift"]
        noise = max((h["p75"] - h["p25"]) / 1.349, 0.5)
    except Exception:
        pass
    cand = []
    for x in targets:
        for w in N.SUPPORTED_WINDOWS:
            est = N.estimate(t, x, N.WINDOWS_DAYS[w], use_cat, None if use_cat else trig_mech, pooled)
            if est["grade"] == "insufficient" or "probability" not in est:
                continue
            if est["n_events_in_window"] < 1:
                continue
            base = N.baseline_unconditional(t, x, N.WINDOWS_DAYS[w])
            cand.append((est["probability"], x, w, est, base))
    cand.sort(key=lambda c: -c[0])
    preds = []
    for p, x, w, est, base in cand[:CONFIG["max_predictions_per_story_company"]]:
        xl = N.categories()[x]["label"]
        window_days = N.WINDOWS_DAYS[w]
        impact = market_impact(t, x, studies, noise)
        preds.append({
            "company": t, "trigger_id": story["id"], "target": x, "target_label": xl, "horizon": w, "window_days": window_days,
            "target_definition": (f"A development of type '{xl}' concerning {t} is publicly reported (official release, or at least two independent "
                                  f"publishers) and is dated between the forecast start and expiry, in an independent episode from the trigger story."),
            "target_type": "reported_development", "occurrence_probability": {"status": "not_estimated"},
            "probability": N.round_probability(p), "probability_raw": round(p, 4),
            "interval_90": [round(est["interval_90"][0], 3), round(est["interval_90"][1], 3)],
            "time_to_event": est["time_to_event"],
            "unconditional_probability": round(base["probability"], 3) if "probability" in base else None,
            "reference_class": {"basis": "pooled" if pooled else "own", "trigger_category": use_cat, "trigger_mechanism": trig_mech,
                                "raw_triggers": len(own), "effective_independent": n_trig, "informative_at_window": est["n_informative"],
                                "events_in_window": est["n_events_in_window"],
                                "trigger_events": sorted({o["event_id"] for o in own})},
            "explanation": _explain(est, base, tl, xl, w, pooled),
            "grades": {"calibration": "uncalibrated: no matured out-of-sample record yet", "confidence": est["grade"],
                       "data_quality": "catalogue_selected: only notable verified events are catalogued; absence of a catalogued follow-up is not proof nothing happened"},
            "invalidators": ["A change in policy regime or market regime that differs from the catalogued precedents",
                             "The follow-up happens but is reported by a single publisher only (would be inconclusive)",
                             "The follow-up happens outside the window"],
            "conditional_market_impact": impact})
    if not preds:
        return {**base_out, "status": "no_reliable_estimate",
                "reason": "No follow-up category has appeared within the supported windows after earlier triggers, so no probability can be supported."}
    sc = N.first_event_distribution(t, use_cat, None if use_cat else trig_mech, 90, pooled)
    scenario = None
    if sc:
        scenario = {**sc, "company": t, "trigger_id": story["id"], "model_version": MODEL_VERSION,
                    "labels": {k: (N.categories()[k]["label"] if k in N.categories() else "No catalogued follow-up") for k in sc["probabilities"]}}
    return {**base_out, "status": "estimated", "predictions": preds, "scenario_set": scenario}


def eligible(story: dict) -> bool:
    return (story["importance"]["score"] >= CONFIG["min_importance"] and story["classification"].get("novelty", {}).get("status") != "repeat")


def generate(stories: list[dict], studies: list[dict], baselines: dict, ledger: L.Ledger, now: datetime | None = None) -> dict:
    """Create forecasts for eligible stories and write new ones to the ledger. Idempotent: reruns add nothing new."""
    now = now or datetime.now(timezone.utc)
    register(ledger, now)
    mv_hash = L.config_hash(CONFIG)
    existing = ledger.predictions()
    open_keys: dict[tuple, str] = {}
    for pid, p in existing.items():
        if ledger.latest_status(pid)["status"] == "pending" and p["forecast_expiry"] > L.now_iso(now):
            open_keys[(p["company"], p["target"], p["horizon"])] = pid
    report, created, skipped, updated = [], 0, 0, 0
    for s in stories:
        if not eligible(s):
            continue
        for comp in s["classification"]["companies"]:
            if comp["relevance"] < CONFIG["min_relevance"]:
                continue
            res = predict_for_company(s, comp, studies, baselines, now)
            entry = {"story_id": s["id"], "ticker": comp["ticker"], "status": res["status"], "reason": res.get("reason"),
                     "trigger": res["trigger"], "trigger_label": res.get("trigger_label"), "n_independent_triggers": res.get("n_independent_triggers"),
                     "pooled": res.get("pooled"), "prediction_ids": [], "linked_existing": [], "scenario_id": None, "scenario": None}
            for p in res["predictions"]:
                pid = L.prediction_id(p["company"], s["id"], p["target"], p["horizon"], MODEL_VERSION)
                key = (p["company"], p["target"], p["horizon"])
                if pid in existing:
                    entry["prediction_ids"].append(pid)
                    skipped += 1
                    continue
                if key in open_keys:
                    orig = ledger.predictions()[open_keys[key]]
                    cur = ledger.latest_probability(open_keys[key])["probability"]
                    entry["linked_existing"].append(open_keys[key])
                    if abs(p["probability"] - (cur or 0)) >= 0.10 and orig["reference_class"].get("trigger_category") != p["reference_class"]["trigger_category"]:
                        ledger.add_update(open_keys[key], p["probability"], None,
                                          f"New trigger story {s['id']} of a different category ({p['reference_class']['trigger_category']}) re-estimates this target.",
                                          [{"kind": "new_story", "story_id": s["id"], "title": s["title"], "published_at": s["published_at"]}], MODEL_VERSION, now)
                        updated += 1
                    continue
                expiry = (now + timedelta(days=p["window_days"])).isoformat(timespec="seconds")
                rec = {"prediction_id": pid, "company": p["company"], "trigger_id": s["id"], "target": p["target"],
                       "target_label": p["target_label"], "target_definition": p["target_definition"], "target_type": p["target_type"],
                       "occurrence_probability": p["occurrence_probability"], "probability": p["probability"], "probability_raw": p["probability_raw"],
                       "interval_90": p["interval_90"], "time_to_event": p["time_to_event"], "unconditional_probability": p["unconditional_probability"],
                       "horizon": p["horizon"], "window_days": p["window_days"], "forecast_start": now.isoformat(timespec="seconds"),
                       "forecast_expiry": expiry, "reference_class": p["reference_class"], "explanation": p["explanation"], "grades": p["grades"],
                       "invalidators": p["invalidators"], "conditional_market_impact": p["conditional_market_impact"],
                       "model_name": MODEL_NAME, "model_version": MODEL_VERSION, "model_config_hash": mv_hash,
                       "trigger": {"story_id": s["id"], "title": s["title"], "url": s["url"], "publisher": s["publisher"],
                                   "published_at": s["published_at"], "available_at": s.get("available_at"), "category": res["trigger"]["category"],
                                   "classification": {k: comp[k] for k in ("story_direction", "financial_direction", "financial_magnitude", "category", "mechanism")}},
                       "analogue_event_ids": [a["event_id"] for a in s.get("analogues", [])],
                       "evidence": [{"kind": "current_story", "story_id": s["id"], "title": s["title"], "published_at": s["published_at"]},
                                    {"kind": "historical_frequency", "events": p["reference_class"]["trigger_events"],
                                     "independent_triggers": p["reference_class"]["effective_independent"]}],
                       "input_snapshot": {"catalogue_events": len(E.events()), "catalogue_end": N.catalogue_end().date().isoformat(),
                                          "taxonomy": CONFIG["taxonomy"], "story_published_at": s["published_at"]}}
                if ledger.add_prediction(rec, now):
                    created += 1
                    open_keys[key] = pid
                entry["prediction_ids"].append(pid)
            sc = res.get("scenario_set")
            if sc:
                sid = L.prediction_id(comp["ticker"], s["id"], "scenario_set", "90d", MODEL_VERSION)
                dist = {k: round(v, 4) for k, v in sc["probabilities"].items()}
                tot = sum(dist.values())
                dist = {k: v / tot for k, v in dist.items()}
                entry["scenario_id"], entry["scenario"] = sid, {**sc, "probabilities": dist}
                if sid not in ledger.predictions():
                    rec = {"prediction_id": sid, "company": comp["ticker"], "trigger_id": s["id"], "target": "scenario_set",
                           "target_label": "First catalogued development within 90 days (or none)",
                           "target_definition": "Which category of development is first reported within 90 days (mutually exclusive; 'none_catalogued' = none).",
                           "target_type": "reported_development", "occurrence_probability": {"status": "not_estimated"}, "probability": None,
                           "distribution": dist, "horizon": "90d", "window_days": 90, "forecast_start": now.isoformat(timespec="seconds"),
                           "forecast_expiry": (now + timedelta(days=90)).isoformat(timespec="seconds"),
                           "reference_class": {"basis": "pooled" if res.get("pooled") else "own", "raw_triggers": sc["n_triggers"], "effective_independent": sc["n_triggers"],
                                               "trigger_category": res["trigger"]["category"], "counts": sc["counts"]},
                           "explanation": "Share of earlier independent episodes (with a full 90-day follow-up) whose first catalogued development was of each category. " + sc["note"],
                           "grades": {"calibration": "uncalibrated", "confidence": sc["grade"], "data_quality": "catalogue_selected"},
                           "model_name": MODEL_NAME, "model_version": MODEL_VERSION, "model_config_hash": mv_hash,
                           "trigger": {"story_id": s["id"], "title": s["title"], "url": s["url"], "publisher": s["publisher"], "published_at": s["published_at"], "available_at": s.get("available_at")},
                           "evidence": [{"kind": "historical_frequency", "counts": sc["counts"]}], "invalidators": ["Regime change", "Single-publisher reporting"],
                           "input_snapshot": {"catalogue_end": N.catalogue_end().date().isoformat()}}
                    if ledger.add_prediction(rec, now):
                        created += 1
            report.append(entry)
    return {"model_version": MODEL_VERSION, "created": created, "already_recorded": skipped, "updated": updated, "entries": report}
