"""Evaluation of next-news forecasts: live track record from the ledger, and a chronological backtest on the catalogue.

Live track record: only predictions with a resolved, scorable outcome are scored (occurred = 1; not_observed_by_expiry with
adequate coverage = 0). Inconclusive, unscorable and pending forecasts are listed but never scored. Both the ORIGINAL probability
and the LATEST (after updates) are scored separately. Predictions made from one trigger story are dependent, so intervals use a
bootstrap over trigger stories.

Backtest: for every historical trigger (one per independence cluster and company) the model sees only catalogue events dated
at or before the trigger, predicts every (follow-up category, window) it can support, and is scored against what the
catalogue later shows. This tests the method on the catalogue; it is NOT live performance and it inherits the catalogue's
selection (a miss means "no catalogued follow-up"). Windows 7, 30, 90 and 180 days; 24 hours is not testable because catalogue
dates have one-day resolution.

Labels: fewer than 30 independent trigger clusters -> "insufficient_data" (numbers shown for transparency, no claim);
30-99 -> "provisional"; 100+ -> "evaluated". Nothing here is "validated".
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from meridian import ledger as L
from meridian import newsseq as N

EPS = 1e-6
BACKTEST_WINDOWS = (7, 30, 90, 180)


def label_for(n_clusters: int) -> str:
    return "insufficient_data" if n_clusters < 30 else "provisional" if n_clusters < 100 else "evaluated"


def brier(p: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2)) if len(p) else float("nan")


def log_loss(p: np.ndarray, y: np.ndarray) -> float:
    p = np.clip(p, EPS, 1 - EPS)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(p) else float("nan")


def multiclass_brier(dist: dict, outcome: str) -> float:
    return float(sum((dist.get(k, 0.0) - (1.0 if k == outcome else 0.0)) ** 2 for k in set(dist) | {outcome}))


def multiclass_log_loss(dist: dict, outcome: str) -> float:
    return float(-math.log(max(dist.get(outcome, 0.0), EPS)))


def calibration(p: np.ndarray, y: np.ndarray, bins=(0, 0.1, 0.2, 0.35, 0.5, 0.75, 1.0001)) -> list[dict]:
    out = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (p >= lo) & (p < hi)
        if m.sum():
            out.append({"bin": f"{lo:.2f}-{min(hi, 1):.2f}", "n": int(m.sum()), "mean_predicted": round(float(p[m].mean()), 3),
                        "observed_frequency": round(float(y[m].mean()), 3)})
    return out


def calibration_error(cal: list[dict]) -> float | None:
    n = sum(b["n"] for b in cal)
    return round(sum(b["n"] * abs(b["mean_predicted"] - b["observed_frequency"]) for b in cal) / n, 3) if n else None


def cluster_bootstrap(values_by_cluster: dict[str, list[float]], sims: int = 2000, seed: int = 20261220) -> dict | None:
    """Mean of per-observation values with a bootstrap over clusters (dependent observations stay together)."""
    keys = list(values_by_cluster)
    if len(keys) < 5:
        return None
    rng = np.random.default_rng(seed)
    means = []
    for _ in range(sims):
        pick = rng.integers(0, len(keys), len(keys))
        vals = [v for i in pick for v in values_by_cluster[keys[i]]]
        means.append(np.mean(vals))
    lo, hi = np.quantile(means, [0.05, 0.95])
    allv = [v for k in keys for v in values_by_cluster[k]]
    return {"mean": round(float(np.mean(allv)), 4), "ci90": [round(float(lo), 4), round(float(hi), 4)], "clusters": len(keys)}


# ------------------------------------------------------------------ live track record

def track_record(ledger: L.Ledger) -> dict:
    rows = ledger.rows()
    preds = ledger.predictions()
    table, scored = [], []
    for pid, p in preds.items():
        st = ledger.latest_status(pid, rows)
        rec = st["record"]
        lp = ledger.latest_probability(pid, rows)
        ups = [r for r in ledger.of_type("update", rows) if r["prediction_id"] == pid]
        row = {"prediction_id": pid, "company": p["company"], "target": p["target"], "target_label": p["target_label"], "horizon": p["horizon"],
               "created_at": p["created_at"], "forecast_expiry": p["forecast_expiry"], "original_probability": p.get("probability"),
               "latest_probability": lp["probability"], "distribution": p.get("distribution"), "updates": len(ups),
               "status": st["status"], "model_version": p["model_version"], "trigger_id": p["trigger_id"], "trigger_title": p["trigger"]["title"],
               "confidence": p["grades"]["confidence"], "needs_review": bool(rec and (rec.get("extra") or {}).get("needs_review"))}
        table.append(row)
        if st["status"] in ("occurred", "partially_occurred") or (st["status"] == "not_observed_by_expiry" and (rec.get("extra") or {}).get("scorable")):
            outcome = (rec.get("extra") or {}).get("outcome_category") or ("none_catalogued" if st["status"] != "occurred" else None)
            if p["target"] == "scenario_set":
                scored.append({**row, "kind": "multiclass", "outcome": outcome or "none_catalogued"})
            elif st["status"] != "partially_occurred":
                scored.append({**row, "kind": "binary", "y": 1.0 if st["status"] == "occurred" else 0.0,
                               "unconditional": p.get("unconditional_probability")})
    binary = [s for s in scored if s["kind"] == "binary"]
    multi = [s for s in scored if s["kind"] == "multiclass"]
    out = {"counts": {"total": len(table), **{k: sum(1 for r in table if r["status"] == k) for k in L.STATUSES}},
           "predictions": sorted(table, key=lambda r: r["created_at"], reverse=True), "scored_binary": len(binary), "scored_scenario": len(multi)}
    clusters = {s["trigger_id"] for s in scored}
    out["independent_triggers_scored"] = len(clusters)
    out["label"] = label_for(len(clusters))
    if binary:
        y = np.array([s["y"] for s in binary])
        po = np.array([s["original_probability"] for s in binary])
        pl = np.array([s["latest_probability"] for s in binary])
        pu = np.array([s["unconditional"] if s["unconditional"] is not None else np.nan for s in binary])
        ok = ~np.isnan(pu)
        cal = calibration(po, y)
        by = {}
        for s in binary:
            by.setdefault(s["trigger_id"], []).append((s["original_probability"] - s["y"]) ** 2)
        out["binary"] = {"n": len(binary), "brier_original": round(brier(po, y), 4), "brier_latest": round(brier(pl, y), 4),
                         "log_loss_original": round(log_loss(po, y), 4),
                         "brier_unconditional_baseline": round(brier(pu[ok], y[ok]), 4) if ok.any() else None,
                         "observed_frequency": round(float(y.mean()), 3), "calibration": cal, "calibration_error": calibration_error(cal),
                         "brier_ci90": cluster_bootstrap(by)}
    if multi:
        out["scenario"] = {"n": len(multi),
                           "brier": round(float(np.mean([multiclass_brier(ledger.predictions()[s["prediction_id"]]["distribution"], s["outcome"]) for s in multi])), 4),
                           "log_loss": round(float(np.mean([multiclass_log_loss(ledger.predictions()[s["prediction_id"]]["distribution"], s["outcome"]) for s in multi])), 4)}

    def split(key: str) -> dict:
        res = {}
        for v in sorted({str(r[key]) for r in scored if r["kind"] == "binary"}):
            sub = [r for r in scored if r["kind"] == "binary" and str(r[key]) == v]
            yy = np.array([r["y"] for r in sub])
            pp = np.array([r["original_probability"] for r in sub])
            res[v] = {"n": len(sub), "brier": round(brier(pp, yy), 4), "label": label_for(len({r["trigger_id"] for r in sub}))}
        return res

    out["by_company"], out["by_horizon"], out["by_model_version"], out["by_category"] = split("company"), split("horizon"), split("model_version"), split("target")
    out["reading"] = ("Only forecasts with a verified outcome, or a window that ended with adequate feed coverage, are scored. Inconclusive and "
                      "unscorable forecasts are listed but not scored. Fewer than 30 independent triggers means the numbers describe the test, not skill.")
    return out


# ------------------------------------------------------------------ backtest on the catalogue

def _observed(ticker: str, trig: dict, target: str, window: int) -> int:
    end = trig["date"] + pd.Timedelta(days=window)
    return int(any(o["ticker"] == ticker and o["category"] == target and trig["date"] < o["date"] <= end and o["cluster"] != trig["cluster"]
                   for o in N.observations()))


def backtest(windows=BACKTEST_WINDOWS) -> dict:
    cats = list(N.categories())
    end = N.catalogue_end()
    rows = []
    seen = set()
    for o in N.observations():
        key = (o["cluster"], o["ticker"])
        if key in seen:
            continue
        seen.add(key)
        for w in windows:
            if o["date"] + pd.Timedelta(days=w) > end:
                continue          # outcome not fully observable: excluded, not counted as a miss
            for x in cats:
                pooled = False
                est = N.estimate(o["ticker"], x, w, o["category"], None, False, as_of=o["date"])
                if est["n_informative"] < N.MIN_TRIGGERS and o["mechanism"] in N.SEQUENCE_POOLABLE:
                    est, pooled = N.estimate(o["ticker"], x, w, o["category"], None, True, as_of=o["date"]), True
                if est["n_informative"] < N.MIN_TRIGGERS or "probability" not in est:
                    continue
                base = N.baseline_unconditional(o["ticker"], x, w, as_of=o["date"])
                if "probability" not in base:
                    continue
                rows.append({"cluster": o["cluster"], "ticker": o["ticker"], "category": x, "window": w, "trigger": o["event_id"],
                             "date": o["date"], "p": est["probability"], "p_rounded": N.round_probability(est["probability"]),
                             "p_base": base["probability"], "y": _observed(o["ticker"], o, x, w), "pooled": pooled,
                             "grade": est["grade"]})
    if not rows:
        return {"status": "no_forecasts_possible", "n_forecasts": 0, "label": "insufficient_data",
                "reading": "No (trigger, target) pair had five independent earlier triggers as of its date."}
    df = pd.DataFrame(rows)
    y, p, pb = df["y"].to_numpy(float), df["p"].to_numpy(float), df["p_base"].to_numpy(float)
    prior_rate = df["y"].mean()
    by_cluster = {c: list(g) for c, g in (df.assign(d=(df["p"] - df["y"]) ** 2 - (df["p_base"] - df["y"]) ** 2).groupby("cluster")["d"])}
    diff = cluster_bootstrap(by_cluster)
    n_clusters = int(df["cluster"].nunique())
    cal = calibration(p, y)

    def part(col: str) -> dict:
        out = {}
        for v, g in df.groupby(col):
            out[str(v)] = {"n_forecasts": int(len(g)), "clusters": int(g["cluster"].nunique()), "brier_model": round(brier(g["p"].to_numpy(float), g["y"].to_numpy(float)), 4),
                           "brier_unconditional": round(brier(g["p_base"].to_numpy(float), g["y"].to_numpy(float)), 4),
                           "label": label_for(int(g["cluster"].nunique()))}
        return out

    first, last = df["date"].min(), df["date"].max()
    half = df["date"].sort_values().iloc[len(df) // 2]
    h1, h2 = df[df["date"] < half], df[df["date"] >= half]
    return {"status": "run", "method": "Walk-forward on the verified catalogue; information limited to events dated at or before each trigger.",
            "label": label_for(n_clusters), "n_forecasts": int(len(df)), "independent_trigger_clusters": n_clusters,
            "trigger_period": [first.date().isoformat(), last.date().isoformat()], "windows_days": list(windows),
            "events_in_catalogue": len({o["event_id"] for o in N.observations()}),
            "model": {"brier": round(brier(p, y), 4), "log_loss": round(log_loss(p, y), 4), "brier_rounded_5pt": round(brier(df["p_rounded"].to_numpy(float), y), 4)},
            "baselines": {"unconditional_any_trigger": {"brier": round(brier(pb, y), 4), "log_loss": round(log_loss(pb, y), 4)},
                          "constant_sample_rate": {"p": round(float(prior_rate), 4), "brier": round(brier(np.full(len(y), prior_rate), y), 4),
                                                   "note": "uses the whole sample's rate: a favourable-to-baseline comparison (mild look-ahead in the baseline's favour)"}},
            "model_minus_unconditional_brier": diff, "calibration": cal, "calibration_error": calibration_error(cal),
            "observed_frequency": round(float(y.mean()), 4), "mean_predicted": round(float(p.mean()), 4),
            "by_window": part("window"), "by_company": part("ticker"), "by_target_category": part("category"),
            "stability": {"first_half_brier_model": round(brier(h1["p"].to_numpy(float), h1["y"].to_numpy(float)), 4) if len(h1) else None,
                          "first_half_brier_unconditional": round(brier(h1["p_base"].to_numpy(float), h1["y"].to_numpy(float)), 4) if len(h1) else None,
                          "second_half_brier_model": round(brier(h2["p"].to_numpy(float), h2["y"].to_numpy(float)), 4) if len(h2) else None,
                          "second_half_brier_unconditional": round(brier(h2["p_base"].to_numpy(float), h2["y"].to_numpy(float)), 4) if len(h2) else None},
            "limitations": ["The catalogue is a selection of notable events: a 'miss' means no catalogued follow-up.",
                            "Forecasts for different categories and windows from one trigger are dependent: counts are by independent trigger cluster.",
                            "Events one day apart cannot test 24-hour forecasts.",
                            "The catalogue was assembled with knowledge of later events; the selection itself may favour memorable sequences.",
                            "Not live performance. Live predictions are scored separately from the ledger."],
            "promotion": {"status": "experimental",
                          "requirements": "The model must beat the unconditional baseline in both halves on at least 100 independent trigger clusters, with a calibration error below 0.05, before it is treated as better than the baseline."}}
