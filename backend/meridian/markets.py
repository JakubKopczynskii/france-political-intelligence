"""
Market Impact: observed history and two estimated models, kept visibly separate.

1. Benchmark board      observed levels (only where redistribution is allowed) and changes.
2. Event-study model    OBSERVED moves of each asset around past episodes of the same type
                        (base = last close before the event date; +1, +5, +20 trading days).
3. Factor model         ESTIMATED: OLS of each asset's 20-trading-day changes on factor changes over
                        the last 10 years (non-overlapping windows), applied to a scenario's stated shocks.

Changes are expressed per series: % for prices/FX/indices, basis points for yields, percentage points
for inflation rates.
"""
from __future__ import annotations

import math
from datetime import date

import numpy as np
import pandas as pd

from meridian import series as S

WINDOWS = {"1d": 1, "5d": 5, "20d": 20}
FACTOR_WINDOW = 20
FACTOR_YEARS = 10


def change(spec: S.SeriesSpec, a: float, b: float) -> float:
    """Change from a to b in the series' natural unit."""
    if spec.change_unit == "bp":
        return (b - a) * 100.0
    if spec.change_unit == "pp":
        return b - a
    return (b / a - 1.0) * 100.0


def unit_label(spec: S.SeriesSpec) -> str:
    return {"bp": "bp", "pp": "pp"}.get(spec.change_unit, "%")


# ------------------------------------------------------------------ board

def board_entry(series_id: str, today: date | None = None) -> dict:
    spec = S.SERIES[series_id]
    s, err = S.try_load(series_id, "2015-01-01")
    base = {"id": series_id, "label": spec.label, "unit": spec.unit, "change_unit": unit_label(spec),
            "frequency": spec.frequency, "region": spec.region, "asset_class": spec.asset_class,
            "source_id": spec.source_id, "redistribution": spec.redistribution}
    if s is None:
        return {**base, "available": False, "error": err}
    last_date = s.index[-1]
    age, stale = S.staleness_days(spec, last_date, today)

    def chg_since(days: int):
        target = last_date - pd.Timedelta(days=days)
        prior = s[s.index <= target]
        return None if prior.empty else round(change(spec, float(prior.iloc[-1]), float(s.iloc[-1])), 2)

    ytd_base = s[s.index < pd.Timestamp(last_date.year, 1, 1)]
    one_year = s[s.index >= last_date - pd.Timedelta(days=365)]
    pct_rank = float((one_year <= s.iloc[-1]).mean() * 100) if len(one_year) > 20 else None
    out = {**base, "available": True, "last_date": last_date.date().isoformat(), "age_days": age, "stale": stale,
           "change_1d": chg_since(1 if spec.frequency == "daily" else 31) if len(s) > 1 else None,
           "change_1m": chg_since(30), "change_1y": chg_since(365),
           "change_ytd": None if ytd_base.empty else round(change(spec, float(ytd_base.iloc[-1]), float(s.iloc[-1])), 2),
           "percentile_1y": None if pct_rank is None else round(pct_rank)}
    if spec.redistribution == "full":
        out["value"] = round(float(s.iloc[-1]), 4)
        tail = s[s.index >= last_date - pd.Timedelta(days=400)]
        if spec.frequency == "daily":
            tail = tail.resample("W-FRI").last().dropna()
        out["history"] = [[d.date().isoformat(), round(float(v), 4)] for d, v in tail.items()]
    else:
        # Derived only: an indexed path (start = 100) shows shape without republishing levels.
        tail = s[s.index >= last_date - pd.Timedelta(days=400)].resample("W-FRI").last().dropna()
        if len(tail):
            out["history_indexed"] = [[d.date().isoformat(), round(float(v / tail.iloc[0] * 100), 2)]
                                      for d, v in tail.items()]
    return out


def spread_entry(sp: dict) -> dict:
    a, ea = S.try_load(sp["a"], "2015-01-01")
    b, eb = S.try_load(sp["b"], "2015-01-01")
    if a is None or b is None:
        return {**sp, "available": False, "error": ea or eb}
    df = pd.concat([a, b], axis=1, keys=["a", "b"]).dropna()
    if df.empty:
        return {**sp, "available": False, "error": "no overlapping dates"}
    diff = (df["a"] - df["b"]) * 100
    one_year = diff[diff.index >= diff.index[-1] - pd.Timedelta(days=365)]
    five_year = diff[diff.index >= diff.index[-1] - pd.Timedelta(days=5 * 365)]
    tail = diff[diff.index >= diff.index[-1] - pd.Timedelta(days=5 * 365)]
    if S.SERIES[sp["a"]].frequency == "daily" and S.SERIES[sp["b"]].frequency == "daily":
        tail = tail.resample("W-FRI").last().dropna()
    return {**sp, "available": True, "unit": "bp", "last_date": diff.index[-1].date().isoformat(),
            "value_bp": round(float(diff.iloc[-1]), 1),
            "percentile_1y": round(float((one_year <= diff.iloc[-1]).mean() * 100)),
            "percentile_5y": round(float((five_year <= diff.iloc[-1]).mean() * 100)),
            "history": [[d.date().isoformat(), round(float(v), 1)] for d, v in tail.items()]}


# ------------------------------------------------------------------ event study

def event_window_changes(s: pd.Series, spec: S.SeriesSpec, event: str) -> dict | None:
    """Moves of one series around one event. None if no data near the event."""
    ev = pd.Timestamp(event)
    before = s[s.index < ev]
    after = s[s.index >= ev]
    if before.empty or after.empty or (ev - before.index[-1]).days > 7:
        return None
    base_val = float(before.iloc[-1])
    out = {"base_date": before.index[-1].date().isoformat()}
    for name, n in WINDOWS.items():
        if len(after) >= n:
            out[name] = round(change(spec, base_val, float(after.iloc[n - 1])), 2)
    return out


def summarise(values: list[float]) -> dict | None:
    if not values:
        return None
    arr = np.array(values, dtype=float)
    return {"n": int(len(arr)), "median": round(float(np.median(arr)), 2), "min": round(float(arr.min()), 2),
            "max": round(float(arr.max()), 2),
            "share_negative": round(float((arr < 0).mean()), 2)}


def event_study(cfg: dict) -> dict:
    rows = []
    for asset in cfg["assets"]:
        spec = S.SERIES[asset]
        s, err = S.try_load(asset, "1985-01-01")
        per_ep = []
        for ep in cfg["episodes"]:
            ch = None if s is None else event_window_changes(s, spec, str(ep["date"]))
            per_ep.append({"date": str(ep["date"]), "label": ep["label"], **(ch or {"missing": True})})
        summary = {w: summarise([e[w] for e in per_ep if w in e]) for w in WINDOWS}
        rows.append({"asset": asset, "label": spec.label, "unit": unit_label(spec), "error": err,
                     "episodes": per_ep, "summary": summary})
    return {"label": cfg.get("label"), "note": cfg.get("note"), "episodes": cfg["episodes"], "assets": rows,
            "method": "Observed change from the last close before each event date to the close 1, 5 and 20 "
                      "trading days later. These are historical observations, not forecasts. With so few "
                      "episodes, the median is fragile and other news in the window is not removed."}


# ------------------------------------------------------------------ factor model

def _window_changes(s: pd.Series, spec: S.SeriesSpec, idx: pd.DatetimeIndex) -> pd.Series:
    aligned = s.reindex(idx, method="ffill")
    vals = aligned.to_numpy(dtype=float)
    out = [change(spec, vals[i - 1], vals[i]) if np.isfinite(vals[i - 1]) and np.isfinite(vals[i]) else np.nan
           for i in range(1, len(vals))]
    return pd.Series(out, index=idx[1:])


def ols(y: np.ndarray, X: np.ndarray) -> dict:
    """OLS with intercept. Returns coefficients, covariance, R² and residual s.d."""
    n, k = X.shape
    Xc = np.column_stack([np.ones(n), X])
    beta, *_ = np.linalg.lstsq(Xc, y, rcond=None)
    resid = y - Xc @ beta
    dof = max(n - k - 1, 1)
    sigma2 = float(resid @ resid / dof)
    cov = sigma2 * np.linalg.pinv(Xc.T @ Xc)
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1 - float(resid @ resid) / ss_tot if ss_tot > 0 else 0.0
    return {"beta": beta, "cov": cov, "r2": r2, "resid_sd": math.sqrt(sigma2), "n": n}


def factor_model(cfg: dict, scenarios: dict, today: date | None = None) -> dict:
    today = today or date.today()
    start = f"{today.year - FACTOR_YEARS - 1}-01-01"
    factors = cfg["factors"]
    loaded = {}
    for sid in set(factors) | set(cfg["assets"]):
        s, err = S.try_load(sid, start)
        if s is None:
            return {"available": False, "error": f"{sid}: {err}"}
        loaded[sid] = s
    # Common daily calendar = trading days of the first asset; sample every FACTOR_WINDOW days.
    cal = loaded[cfg["assets"][0]].index
    cal = cal[cal >= pd.Timestamp(today.year - FACTOR_YEARS, today.month, 1)]
    idx = cal[::FACTOR_WINDOW]
    fx = pd.concat({f: _window_changes(loaded[f], S.SERIES[f], idx) for f in factors}, axis=1)
    out_assets = []
    for asset in cfg["assets"]:
        if asset in factors:
            others = [f for f in factors if f != asset]
        else:
            others = factors
        y = _window_changes(loaded[asset], S.SERIES[asset], idx)
        df = pd.concat([y.rename("y"), fx[others]], axis=1).dropna()
        if len(df) < 30:
            out_assets.append({"asset": asset, "available": False, "error": "fewer than 30 observations"})
            continue
        fit = ols(df["y"].to_numpy(), df[others].to_numpy())
        se = np.sqrt(np.diag(fit["cov"]))
        coefs = [{"factor": f, "label": S.SERIES[f].label, "unit": unit_label(S.SERIES[f]),
                  "beta": round(float(fit["beta"][i + 1]), 4), "se": round(float(se[i + 1]), 4),
                  "t": round(float(fit["beta"][i + 1] / se[i + 1]), 2) if se[i + 1] > 0 else None}
                 for i, f in enumerate(others)]
        impacts = {}
        for name, sc in scenarios.items():
            shock = np.array([float((sc.get("shocks") or {}).get(f, 0.0)) for f in others])
            b = fit["beta"][1:]
            point = float(shock @ b)
            cov_b = fit["cov"][1:, 1:]
            se_pred = math.sqrt(max(float(shock @ cov_b @ shock), 0.0))
            impacts[name] = {"point": round(point, 2), "low": round(point - 1.64 * se_pred, 2),
                             "high": round(point + 1.64 * se_pred, 2),
                             "typical_noise": round(fit["resid_sd"], 2)}
        out_assets.append({"asset": asset, "label": S.SERIES[asset].label, "unit": unit_label(S.SERIES[asset]),
                           "available": True, "n": fit["n"], "r2": round(fit["r2"], 3),
                           "coefficients": coefs, "impacts": impacts})
    return {"available": True, "factors": [{"id": f, "label": S.SERIES[f].label,
                                            "unit": unit_label(S.SERIES[f])} for f in factors],
            "window_days": FACTOR_WINDOW, "years": FACTOR_YEARS, "assets": out_assets,
            "method": f"Ordinary least squares of each asset's {FACTOR_WINDOW}-trading-day change on the "
                      f"same-period change in each factor, using non-overlapping windows over the last "
                      f"{FACTOR_YEARS} years. Scenario impact = Σ beta × stated shock. The range is a 90% "
                      "interval for the coefficient uncertainty only; 'typical noise' is the residual standard "
                      "deviation, i.e. how much the asset moves for reasons the factors do not capture. "
                      "Correlation, not causation."}


def compare_models(es: dict, fm: dict, scenario: str = "bear", window: str = "20d") -> list[dict]:
    """Flag where the historical event model and the factor model point in different directions."""
    out = []
    if not fm.get("available"):
        return out
    fm_by = {a["asset"]: a for a in fm["assets"] if a.get("available")}
    for row in es["assets"]:
        hist = (row["summary"].get(window) or {})
        f = fm_by.get(row["asset"])
        if not hist or not f:
            continue
        h, m = hist["median"], f["impacts"][scenario]["point"]
        noise = 0.1 * max(abs(h), abs(m), 0.5)
        if abs(h) < noise or abs(m) < noise:
            verdict = "inconclusive"
        elif (h > 0) == (m > 0):
            verdict = "agree"
        else:
            verdict = "disagree"
        out.append({"asset": row["asset"], "label": row["label"], "unit": row["unit"],
                    "historical_median": h, "historical_n": hist["n"], "factor_estimate": m,
                    "factor_range": [f["impacts"][scenario]["low"], f["impacts"][scenario]["high"]],
                    "verdict": verdict})
    return out
