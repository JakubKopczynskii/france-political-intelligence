"""Chronological (walk-forward) validation of the event-conditional estimates, with baselines and explicit promotion rules.

Each observation is predicted using only earlier observations whose analysis window had already ended before the predicted
event's first tradable session (no look-ahead). Targets are the stock's total return and abnormal return over the horizon.

Models compared (all for the same targets):
  zero            predicts a 0% return
  market          beta x the benchmark's trailing 250-day mean return over the horizon (a plain CAPM-style drift)
  hist_mean       the stock's own trailing 250-day mean return over the horizon
  class_median    market drift + the median abnormal return of earlier independent clusters in the same reference class
  class_bayes     market drift + the Bayesian posterior mean (cluster means; same prior as the published estimates)
Scoring: MAE, RMSE, volatility-scaled MAE (error divided by trailing volatility over the horizon), directional accuracy,
Brier score and log loss for P(abnormal > 0) (class share with Laplace smoothing against a 0.5 baseline), calibration by
probability band, and coverage of the 90% interval implied by the Bayesian posterior.

Nothing here is validated by default. `promotion_status` applies the thresholds below and says which one fails.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from meridian import equity as E
from meridian import events_meta as EM

HORIZONS = {"d1": 1, "d5": 5, "c30": 21}
CAL_DAYS = {"d1": 3, "d5": 8, "c30": 30}          # calendar days until a horizon's window has ended
MODELS = ("class_median", "class_bayes")
BASELINES = ("zero", "market", "hist_mean")

PROMOTION = {
    "min_predictions": 30,            # a hit rate near 0.6 has a 90% interval of about +/-0.15 at n=30: the smallest n at which
                                      # skill of that size is distinguishable from 0.5 at all
    "min_independent_clusters": 20,   # predictions from one cluster are not independent
    "must_beat_best_baseline_mae": True,
    "must_beat_in_both_halves": True,  # chronological split of the predictions: stability over time
    "directional_lower_bound_above": 0.5,   # 90% Wilson lower bound
    "coverage_90_between": (0.80, 0.97),
    "max_calibration_gap": 0.15,
}


def _wilson_low(k: int, n: int, z: float = 1.645) -> float:
    if n == 0:
        return 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - r) / d


def _trailing(ticker: str, base_date: str, h: int) -> dict:
    co = E.companies()[ticker]
    px = E.prices(co["series"])
    px = px[px.index <= pd.Timestamp(base_date)]
    bench = E.prices(co["benchmarks"]["primary"]).reindex(px.index, method="ffill")
    r, b = px.pct_change().dropna().iloc[-250:], bench.pct_change().dropna().iloc[-250:]
    if len(r) < 120:
        return {}
    beta = float(np.polyfit(b.reindex(r.index).fillna(0), r, 1)[0]) if len(b) > 20 else 1.0
    return {"market": beta * float(b.mean()) * h * 100, "hist_mean": float(r.mean()) * h * 100,
            "vol": float(r.std()) * math.sqrt(h) * 100}


def predictions(studies: list[dict]) -> list[dict]:
    obs = sorted(studies, key=lambda s: (s["event_day"], s["event_id"]))
    rows = []
    for s in obs:
        meta = EM.meta()[s["event_id"]]
        prim = E.primary_benchmark(s["ticker"])
        for hz, h in HORIZONS.items():
            w = s["windows"].get(E._window_key(hz)) or {}
            stock, ab = w.get("stock"), (w.get("abnormal") or {}).get(prim)
            if stock is None or ab is None:
                continue
            cut = pd.Timestamp(s["event_day"])
            prior = [p for p in obs if p["event_id"] != s["event_id"]
                     and pd.Timestamp(p["event_day"]) + pd.Timedelta(days=CAL_DAYS[hz]) < cut
                     and p["ticker"] == s["ticker"] and p["direction"] == s["direction"]
                     and EM.meta()[p["event_id"]]["mechanism"] == meta["mechanism"]]
            clusters = EM.cluster_means(prior, hz)
            tr = _trailing(s["ticker"], s["base_date"], h)
            if len(clusters) < E.MIN_FOR_BAYES or not tr:
                continue
            sd = max(float(np.std(clusters, ddof=1)), 0.5) if len(clusters) > 1 else 1.0
            post = E.bayes_update(clusters, sd, sd)
            p_pos = (sum(1 for c in clusters if c > 0) + 1) / (len(clusters) + 2)
            half = 1.645 * math.sqrt(post["posterior_sd"] ** 2 + sd ** 2)
            rows.append({"event_id": s["event_id"], "ticker": s["ticker"], "kind": s["kind"], "mechanism": meta["mechanism"],
                         "horizon": hz, "day": s["event_day"], "cluster": EM.cluster_of(s["event_id"]),
                         "n_prior_clusters": len(clusters), "actual_total": stock, "actual_abnormal": ab, "p_pos": p_pos,
                         "pred": {"zero": 0.0, "market": tr["market"], "hist_mean": tr["hist_mean"],
                                  "class_median": tr["market"] + float(np.median(clusters)),
                                  "class_bayes": tr["market"] + post["posterior_mean"]},
                         "abn_pred": {"class_median": float(np.median(clusters)), "class_bayes": post["posterior_mean"]},
                         "interval": [post["posterior_mean"] - half, post["posterior_mean"] + half], "vol": tr["vol"]})
    return rows


def _score(rows: list[dict]) -> dict:
    n = len(rows)
    if not n:
        return {"n_predictions": 0}
    out = {"n_predictions": n, "n_independent_clusters": len({r["cluster"] for r in rows}), "models": {}}
    for m in (*BASELINES, *MODELS):
        err = np.array([r["pred"][m] - r["actual_total"] for r in rows])
        vol = np.array([max(r["vol"], 0.5) for r in rows])
        entry = {"mae": round(float(np.abs(err).mean()), 2), "rmse": round(float(np.sqrt((err ** 2).mean())), 2),
                 "mae_vol_scaled": round(float((np.abs(err) / vol).mean()), 3)}
        if m in MODELS:
            hits = sum(1 for r in rows if np.sign(r["abn_pred"][m]) == np.sign(r["actual_abnormal"]))
            entry["directional_accuracy"] = round(hits / n, 2)
            entry["directional_lower_bound_90"] = round(_wilson_low(hits, n), 2)
        out["models"][m] = entry
    y = np.array([1.0 if r["actual_abnormal"] > 0 else 0.0 for r in rows])
    p = np.array([min(max(r["p_pos"], 1e-3), 1 - 1e-3) for r in rows])
    out["probability"] = {"brier_model": round(float(((p - y) ** 2).mean()), 3), "brier_baseline_0.5": round(float(((0.5 - y) ** 2).mean()), 3),
                          "log_loss_model": round(float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()), 3),
                          "log_loss_baseline_0.5": round(math.log(2), 3)}
    bands = []
    for lo, hi in ((0, 0.4), (0.4, 0.6), (0.6, 1.01)):
        sel = [(pp, yy) for pp, yy in zip(p, y) if lo <= pp < hi]
        if sel:
            bands.append({"band": f"{lo:.1f}-{min(hi, 1):.1f}", "n": len(sel), "mean_predicted": round(float(np.mean([a for a, _ in sel])), 2),
                          "observed_share": round(float(np.mean([b for _, b in sel])), 2)})
    out["calibration"] = bands
    out["interval_coverage_90"] = round(float(np.mean([r["interval"][0] <= r["actual_abnormal"] <= r["interval"][1] for r in rows])), 2)
    return out


def promotion_status(score: dict, rows: list[dict]) -> dict:
    """'validated' only if every threshold passes; otherwise 'experimental' with the failing criteria. Applied to class_bayes."""
    P, fails = PROMOTION, []
    n = score.get("n_predictions", 0)
    if n < P["min_predictions"]:
        fails.append(f"only {n} predictions; at least {P['min_predictions']} are needed")
    if score.get("n_independent_clusters", 0) < P["min_independent_clusters"]:
        fails.append(f"only {score.get('n_independent_clusters', 0)} independent clusters; at least {P['min_independent_clusters']} are needed")
    if n:
        m = score["models"]["class_bayes"]
        best = min(score["models"][b]["mae"] for b in BASELINES)
        if m["mae"] >= best:
            fails.append(f"MAE {m['mae']} does not beat the best baseline ({best})")
        if m["directional_lower_bound_90"] <= P["directional_lower_bound_above"]:
            fails.append(f"directional accuracy lower bound {m['directional_lower_bound_90']} is not above 0.5")
        lo, hi = P["coverage_90_between"]
        if not lo <= score["interval_coverage_90"] <= hi:
            fails.append(f"90% interval coverage {score['interval_coverage_90']} is outside {lo}-{hi}")
        gaps = [abs(b["mean_predicted"] - b["observed_share"]) for b in score["calibration"] if b["n"] >= 5]
        if gaps and max(gaps) > P["max_calibration_gap"]:
            fails.append(f"calibration gap {max(gaps):.2f} exceeds {P['max_calibration_gap']}")
        ordered = sorted(rows, key=lambda r: r["day"])
        half = len(ordered) // 2
        if half >= 5:
            for part, name in ((ordered[:half], "earlier"), (ordered[half:], "later")):
                sc = _score(part)["models"]
                if sc["class_bayes"]["mae"] >= min(sc[b]["mae"] for b in BASELINES):
                    fails.append(f"does not beat the baselines in the {name} half of the sample")
    return {"status": "validated" if not fails else "experimental", "failing": fails, "thresholds": {k: v for k, v in P.items()}}


def run(studies: list[dict]) -> dict:
    rows = predictions(studies)
    overall = _score(rows)

    def split(key: str) -> dict:
        out = {}
        for v in sorted({r[key] for r in rows}):
            sub = [r for r in rows if r[key] == v]
            sc = _score(sub)
            out[v] = {"n_predictions": sc["n_predictions"], "n_independent_clusters": sc["n_independent_clusters"],
                      "mae_class_bayes": sc["models"]["class_bayes"]["mae"], "mae_zero": sc["models"]["zero"]["mae"],
                      "mae_market": sc["models"]["market"]["mae"], "mae_hist_mean": sc["models"]["hist_mean"]["mae"],
                      "directional_accuracy": sc["models"]["class_bayes"]["directional_accuracy"],
                      "sufficient": sc["n_predictions"] >= PROMOTION["min_predictions"]}
        return out

    per_horizon = {hz: _score([r for r in rows if r["horizon"] == hz]) for hz in HORIZONS}
    status = {hz: promotion_status(per_horizon[hz], [r for r in rows if r["horizon"] == hz]) for hz in HORIZONS}
    return {"method": __doc__.strip(), "overall": overall, "by_horizon": per_horizon, "promotion": status,
            "by_company": split("ticker"), "by_event_category": split("kind"), "by_mechanism": split("mechanism"),
            "by_model_type": {m: {"mae": overall["models"][m]["mae"], "rmse": overall["models"][m]["rmse"]} for m in (*BASELINES, *MODELS)} if rows else {},
            "model_status": {"validated": [], "experimental": ["class_median", "class_bayes"],
                             "note": "No model is promoted: promotion requires every threshold in PROMOTION to pass."},
            "n_predictions": len(rows)}
