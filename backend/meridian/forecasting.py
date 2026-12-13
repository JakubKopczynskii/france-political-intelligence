"""
Forecast models, automatic resolution and scoring.

Method tiers (see docs/GLOBAL_INTELLIGENCE_PRODUCT_SPEC.md §6B):
  A  model            reproducible statistical model, backtested
  B  reference class  base rate from a documented reference class or empirical distribution
  C  market-implied   comparator only (not produced here)
  D  qualitative      no number; never scored

Every model returns the full forecast record. `update_registry` appends a snapshot only when a question is
new or its probability moved by at least one percentage point, and never after the question's close date.
"""
from __future__ import annotations

import math
import re
import subprocess
from datetime import date, datetime, timedelta, timezone
from html import unescape

import numpy as np
import pandas as pd
import yaml

from meridian import fetch, registry
from meridian import series as S
from meridian.paths import REPO_ROOT, RESEARCH_DIR

HORIZON_BUCKETS = [(10, "7d"), (45, "30d"), (120, "90d"), (550, "12m")]
UPDATE_THRESHOLD = 0.01


def horizon_bucket(days: int) -> str:
    for limit, label in HORIZON_BUCKETS:
        if days <= limit:
            return label
    return "5y"


def git_commit() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, capture_output=True,
                              text=True, timeout=10).stdout.strip() or None
    except Exception:
        return None


def next_business_day(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


# ================================================================== Tier B: UK CPI direction

def ons_release_date(month_label: str) -> date | None:
    """Release date of 'Consumer price inflation, UK: <Month YYYY>' from the ONS release calendar."""
    url = "https://www.ons.gov.uk/releasecalendar?query=consumer%20price%20inflation&release-type=type-upcoming"
    try:
        html = fetch.get(url, ttl_hours=12, browser_agent=True).decode("utf-8", errors="replace")
    except fetch.FetchError:
        return None
    text = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html)))
    m = re.search(rf"Consumer price inflation, UK: {month_label}(?: time series)? Release date: (\d{{1,2}} \w+ \d{{4}})",
                  text)
    return datetime.strptime(m.group(1), "%d %B %Y").date() if m else None


def uk_cpi_direction(today: date) -> dict | None:
    s, err = S.try_load("uk_cpi", None)
    if s is None or len(s) < 60:
        return None
    s = s[s.index >= "1989-01-01"]
    d = s.diff().round(2).dropna()
    last_month = s.index[-1]
    target = last_month + pd.DateOffset(months=1)
    label = target.strftime("%B %Y")
    release = ons_release_date(label)
    if release is None or release <= today:
        return None
    last_change = float(d.iloc[-1])
    prev = d.shift(1)
    if last_change > 0:
        cls, cls_label = d[prev > 0], "months following a rise in the annual rate"
    elif last_change < 0:
        cls, cls_label = d[prev < 0], "months following a fall in the annual rate"
    else:
        cls, cls_label = d[prev == 0], "months following an unchanged annual rate"
    k, n = int((cls > 0).sum()), int(len(cls))
    p_raw = (k + 1) / (n + 2)                  # Laplace-smoothed frequency
    p = round(round(p_raw * 20) / 20, 2)       # Tier B: rounded to 5 points
    base_k, base_n = int((d > 0).sum()), int(len(d))
    current = float(s.iloc[-1])
    return {
        "question_key": f"uk_cpi_up:{target.strftime('%Y-%m')}",
        "question": f"Will UK CPI annual inflation for {label} be higher than {current:.1f}% "
                    f"(the {last_month.strftime('%B %Y')} rate)?",
        "type": "binary", "tier": "B", "category": "inflation", "region": "UK", "theme": "uk-fiscal-gilts",
        "horizon": horizon_bucket((release - today).days),
        "forecast_close": (release - timedelta(days=1)).isoformat(),
        "resolution_deadline": release.isoformat(),
        "resolution_criteria": f"Resolves YES if the first published value of ONS series D7G7 (CPI annual rate) "
                               f"for {label} is strictly greater than {current:.1f}%. Equal or lower resolves NO.",
        "resolution_source": "Office for National Statistics, series D7G7",
        "probability": p, "method_confidence": "low",
        "method": f"Reference class: UK CPI months since 1989 that followed a change in the same direction as the "
                  f"latest one ({cls_label}). {k} of {n} such months saw a further rise. Laplace-smoothed "
                  f"frequency {(p_raw * 100):.1f}%, rounded to the nearest 5 points. No information about the "
                  f"current month's prices is used.",
        "model": {"id": "uk_cpi_reference_class", "version": "1.0.0", "commit": git_commit()},
        "inputs": {"latest_rate": {"value": current, "period": last_month.strftime("%Y-%m"), "series": "uk_cpi"},
                   "latest_change_pp": last_change, "reference_class_n": n, "reference_class_rises": k},
        "baseline": {"name": "Unconditional frequency of a rise (all months since 1989)",
                     "probability": round((base_k + 1) / (base_n + 2), 3)},
        "drivers": ["Momentum in the annual inflation rate", "Base effects from the same month last year"],
        "evidence_for": [f"The annual rate rose last month (+{last_change:.1f}pp)" if last_change > 0
                         else "Rises occur in a large minority of months"],
        "evidence_against": ["Ties (an unchanged rate) resolve NO", "The method ignores this month's price data"],
        "assumptions": ["Past month-to-month persistence in UK CPI is informative about the next release"],
        "would_change": ["Large energy-price or tax changes in the reference month"],
        "analogues": [],
    }


# ================================================================== Tier B: random-walk thresholds

def _empirical_threshold(series_id: str, today: date, horizon_days: int, threshold: float, log: bool,
                         theme: str, category: str, region: str, unit: str, fmt: str, key: str) -> dict | None:
    s, err = S.try_load(series_id, f"{today.year - 11}-01-01")
    if s is None or len(s) < 500:
        return None
    s = s[s.index >= pd.Timestamp(today.year - 10, today.month, 1)]
    target = next_business_day(today + timedelta(days=horizon_days))
    trading_days = int(round(horizon_days * 252 / 365))
    vals = s.to_numpy(dtype=float)
    if log:
        changes = np.log(vals[trading_days:] / vals[:-trading_days])
        outcomes = float(s.iloc[-1]) * np.exp(changes)
    else:
        changes = vals[trading_days:] - vals[:-trading_days]
        outcomes = float(s.iloc[-1]) + changes
    p_raw = float((outcomes > threshold).mean())
    p = round(min(max(p_raw, 0.02), 0.98), 2)
    spec = S.SERIES[series_id]
    current = float(s.iloc[-1])
    last = s.index[-1].date()
    return {
        "question_key": f"{key}:{target.isoformat()}:{threshold}",
        "question": f"Will the {spec.label} be above {fmt.format(threshold)} on {target.day} {target.strftime('%B %Y')}?",
        "type": "binary", "tier": "B", "category": category, "region": region, "theme": theme,
        "horizon": horizon_bucket((target - today).days),
        "forecast_close": (target - timedelta(days=1)).isoformat(),
        "resolution_deadline": target.isoformat(),
        "resolution_criteria": f"Resolves YES if the published {spec.label} for {target.isoformat()} is strictly "
                               f"above {fmt.format(threshold)}. If there is no observation for that date "
                               f"(holiday), the latest earlier observation is used.",
        "resolution_source": f"{spec.label} — source register id '{spec.source_id}'",
        "probability": p, "method_confidence": "medium",
        "method": f"Statistical baseline (random walk): the latest value ({fmt.format(current)} on {last}) plus "
                  f"every historical {trading_days}-trading-day {'log ' if log else ''}change over the last 10 "
                  f"years ({len(changes)} overlapping windows). Share of outcomes above the threshold: "
                  f"{p_raw * 100:.1f}%, clipped to 2–98%. No view on direction is added.",
        "model": {"id": "empirical_random_walk", "version": "1.0.0", "commit": git_commit()},
        "inputs": {"latest": {"value": round(current, 4), "date": last.isoformat(), "series": series_id},
                   "windows": int(len(changes)), "horizon_trading_days": trading_days},
        "baseline": {"name": "Same method (this forecast is itself a baseline)", "probability": p},
        "drivers": ["Distance between the current level and the threshold", "Historical volatility"],
        "evidence_for": [], "evidence_against": [],
        "assumptions": ["Future changes are drawn from the same distribution as the last 10 years",
                        "No drift or mean reversion"],
        "would_change": ["A change in the level of the series", "A volatility regime change"],
        "analogues": [],
    }


def us_10y_threshold(today: date) -> dict | None:
    s, _ = S.try_load("us_10y", None)
    if s is None:
        return None
    threshold = round(round(float(s.iloc[-1]) * 4) / 4, 2)
    return _empirical_threshold("us_10y", today, 30, threshold, False, "us-inflation-fed", "monetary_policy", "US",
                                "%", "{:.2f}%", "us_10y_above")


def brent_threshold(today: date) -> dict | None:
    s, _ = S.try_load("brent", None)
    if s is None:
        return None
    threshold = float(round(float(s.iloc[-1]) / 10) * 10)
    return _empirical_threshold("brent", today, 91, threshold, True, "middle-east-energy", "energy_commodities",
                                "GLOBAL", "USD/bbl", "${:.0f}/bbl", "brent_above")


# ================================================================== Tier A: US recession probit

def nber_table() -> dict:
    with open(RESEARCH_DIR / "data" / "nber_cycles.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def recession_months(table: dict) -> set[pd.Period]:
    months = set()
    for c in table["cycles"]:
        p = pd.Period(c["peak"], "M") + 1
        t = pd.Period(c["trough"], "M")
        while p <= t:
            months.add(p)
            p += 1
    return months


def probit_fit(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    from scipy.optimize import minimize
    from scipy.stats import norm

    def nll(params):
        a, b = params
        p = np.clip(norm.cdf(a + b * x), 1e-9, 1 - 1e-9)
        return -float(np.sum(y * np.log(p) + (1 - y) * np.log(1 - p)))

    res = minimize(nll, x0=np.array([-1.0, -0.5]), method="Nelder-Mead", options={"xatol": 1e-6, "fatol": 1e-8})
    return float(res.x[0]), float(res.x[1])


def recession_dataset() -> tuple[pd.DataFrame, dict]:
    t10, _ = S.try_load("us_10y", None)
    t3, _ = S.try_load("us_3m", None)
    if t10 is None or t3 is None:
        raise RuntimeError("Treasury yields unavailable")
    spread = (t10 - t3).dropna()
    monthly = spread.groupby(spread.index.to_period("M")).mean()
    table = nber_table()
    rec = recession_months(table)
    df = pd.DataFrame({"spread": monthly})
    df["target_month"] = df.index + 12
    df["y"] = [1 if m in rec else 0 for m in df["target_month"]]
    df["target_known"] = df["target_month"] <= pd.Period(table["training_cutoff"], "M")
    return df, table


def recession_backtest(df: pd.DataFrame, start: str = "1995-01") -> dict:
    """Expanding-window out-of-sample backtest; baseline = expanding base rate."""
    from scipy.stats import norm
    known = df[df["target_known"]]
    rows = []
    for t in known.index[known.index >= pd.Period(start, "M")]:
        train = known[known["target_month"] <= t]        # targets observable at time t
        if train["y"].sum() < 2:
            continue
        a, b = probit_fit(train["spread"].to_numpy(), train["y"].to_numpy())
        p = float(norm.cdf(a + b * known.loc[t, "spread"]))
        rows.append((p, float(train["y"].mean()), int(known.loc[t, "y"])))
    arr = np.array(rows)
    brier_model = float(np.mean((arr[:, 0] - arr[:, 2]) ** 2))
    brier_base = float(np.mean((arr[:, 1] - arr[:, 2]) ** 2))
    return {"n_months": len(rows), "recession_months": int(arr[:, 2].sum()), "brier_model": round(brier_model, 4),
            "brier_baseline": round(brier_base, 4),
            "skill_vs_baseline": round(1 - brier_model / brier_base, 3) if brier_base else None,
            "start": start, "note": "Monthly predictions overlap heavily (consecutive months share most "
                                    "information), so the effective sample is roughly the number of recessions."}


def us_recession(today: date) -> dict | None:
    from scipy.stats import norm
    try:
        df, table = recession_dataset()
    except RuntimeError:
        return None
    # Use the latest COMPLETE month of spread data.
    current = pd.Period(today, "M")
    complete = df[df.index < current]
    t = complete.index[-1]
    train = complete[complete["target_known"]]
    a, b = probit_fit(train["spread"].to_numpy(), train["y"].to_numpy())
    x = float(complete.loc[t, "spread"])
    p = round(float(norm.cdf(a + b * x)), 2)
    target = t + 12
    bt = recession_backtest(df)
    base_rate = float(train["y"].mean())
    target_label = target.strftime("%B %Y")
    beats_baseline = bool(bt.get("skill_vs_baseline") and bt["skill_vs_baseline"] > 0)
    backtest_note = (f"Out-of-sample backtest since {bt['start']} ({bt['n_months']} monthly predictions): Brier "
                     f"{bt['brier_model']} vs {bt['brier_baseline']} for the base rate, i.e. the model "
                     f"{'beat' if beats_baseline else 'did NOT beat'} the simple base rate.")
    return {
        "question_key": f"us_recession:{target}",
        "question": f"Will {target_label} fall within a US recession as dated by the NBER?",
        "type": "binary", "tier": "A", "category": "growth", "region": "US", "theme": "us-inflation-fed",
        "horizon": "12m",
        "forecast_close": (target.to_timestamp().date() - timedelta(days=1)).isoformat(),
        "resolution_deadline": f"{target.year + 2}-06-30",
        "resolution_criteria": f"Resolves YES if {target_label} lies within a recession (after a peak, up to and "
                               f"including the trough) in the NBER chronology as published on "
                               f"{target.year + 2}-06-30. Resolved manually by pull request citing nber.org.",
        "resolution_source": "NBER Business Cycle Dating Committee",
        "probability": p, "method_confidence": "low", "experimental": not beats_baseline,
        "method": f"Probit model P = Φ(a + b·spread), where spread is the monthly average of the 10-year minus "
                  f"3-month Treasury yield (Fed H.15) twelve months earlier — the specification of Estrella & "
                  f"Mishkin (1998). Estimated on {len(train)} months from {train.index[0]} with targets up to "
                  f"{table['training_cutoff']}: a = {a:.3f}, b = {b:.3f}. Input: {t} spread = {x:.2f} "
                  f"percentage points. " + backtest_note,
        "model": {"id": "us_recession_probit", "version": "1.0.0", "commit": git_commit(),
                  "parameters": {"a": round(a, 4), "b": round(b, 4)}},
        "inputs": {"spread_10y_3m": {"value": round(x, 3), "month": str(t), "series": ["us_10y", "us_3m"]},
                   "training_months": len(train), "nber_table_last_checked": str(table["last_checked"])},
        "backtest": bt,
        "baseline": {"name": "Share of months in recession, training sample", "probability": round(base_rate, 3)},
        "drivers": ["Slope of the US Treasury yield curve"],
        "evidence_for": ["An inverted or flat yield curve has preceded every US recession since the 1960s"]
                        if x < 0.5 else [],
        "evidence_against": (["A positively sloped curve has rarely preceded a recession within 12 months"]
                             if x >= 0.5 else []) +
                            ["The curve inverted in 2022–24 without a recession following, so the signal has "
                             "weakened"] + ([backtest_note] if not beats_baseline else []),
        "assumptions": ["The historical link between the yield curve and recessions still holds",
                        "No recession after the NBER table's last check has gone unrecorded"],
        "would_change": ["A change in the slope of the yield curve"],
        "analogues": ["global-financial-crisis", "oil-shocks-stagflation"],
    }


MODELS = [uk_cpi_direction, us_10y_threshold, brent_threshold, us_recession]


# ================================================================== registry update

def update_registry(today: date | None = None, now: datetime | None = None, path=None) -> dict:
    today = today or date.today()
    path = path or registry.REGISTRY_FILE
    rows = registry.snapshots(path)
    latest = registry.latest_by_id(rows)
    by_key = {r.get("question_key"): r for r in latest.values()}
    resolved = {r["forecast_id"] for r in registry.resolutions()}
    created, updated, unchanged, errors = [], [], [], []
    for model in MODELS:
        try:
            rec = model(today)
        except Exception as exc:  # a model failure must not stop publishing
            errors.append({"model": model.__name__, "error": f"{type(exc).__name__}: {str(exc)[:200]}"})
            continue
        if rec is None:
            errors.append({"model": model.__name__, "error": "no forecast produced (data unavailable or no "
                                                              "open question)"})
            continue
        prev = by_key.get(rec["question_key"])
        if prev is None:
            rec["forecast_id"] = registry.next_id(registry.snapshots(path), today.year)
            registry.append_snapshot(rec, path, now)
            created.append(rec["forecast_id"])
            continue
        if prev["forecast_id"] in resolved or today > date.fromisoformat(prev["forecast_close"]):
            unchanged.append(prev["forecast_id"])
            continue
        if abs(rec["probability"] - prev["probability"]) >= UPDATE_THRESHOLD:
            rec["forecast_id"] = prev["forecast_id"]
            for k in registry.IMMUTABLE_FIELDS + ("question_key", "forecast_close"):
                rec[k] = prev[k]
            registry.append_snapshot(rec, path, now)
            updated.append(prev["forecast_id"])
        else:
            unchanged.append(prev["forecast_id"])
    return {"created": created, "updated": updated, "unchanged": unchanged, "errors": errors}


# ================================================================== resolution

def _value_on(series_id: str, day: date) -> tuple[float, str] | None:
    s, _ = S.try_load(series_id, None)
    if s is None:
        return None
    upto = s[s.index <= pd.Timestamp(day)]
    if upto.empty or s.index[-1] < pd.Timestamp(day):
        return None      # data for the target date not published yet
    return float(upto.iloc[-1]), upto.index[-1].date().isoformat()


def resolve_due(today: date | None = None, now: datetime | None = None) -> list[dict]:
    """Automatically resolve questions whose outcome is now observable in official data."""
    today = today or date.today()
    done = {r["forecast_id"] for r in registry.resolutions()}
    out = []
    for fid, rec in registry.latest_by_id(registry.snapshots()).items():
        if fid in done or today < date.fromisoformat(rec["resolution_deadline"]):
            continue
        key = rec["question_key"]
        resolution = None
        if key.startswith("uk_cpi_up:"):
            month = pd.Period(key.split(":")[1], "M")
            s, _ = S.try_load("uk_cpi", None)
            if s is not None and pd.Period(s.index[-1], "M") >= month:
                val = float(s[s.index.to_period("M") == month].iloc[0])
                thr = float(rec["inputs"]["latest_rate"]["value"])
                resolution = {"outcome": int(val > thr), "observed_value": val,
                              "observed_label": f"{month.strftime('%B %Y')}: {val:.1f}%",
                              "source_url": "https://www.ons.gov.uk/economy/inflationandpriceindices/timeseries/d7g7/mm23"}
        elif key.startswith(("us_10y_above:", "brent_above:")):
            series_id = "us_10y" if key.startswith("us_10y") else "brent"
            _, target, thr = key.split(":")
            v = _value_on(series_id, date.fromisoformat(target))
            if v:
                resolution = {"outcome": int(v[0] > float(thr)), "observed_value": v[0],
                              "observed_label": f"{v[0]:.2f} on {v[1]}",
                              "source_url": "https://www.federalreserve.gov/releases/h15/" if series_id == "us_10y"
                              else "https://www.eia.gov/dnav/pet/hist/RBRTED.htm"}
        if resolution:
            rec_out = registry.append_resolution({"forecast_id": fid, "resolver": "automatic", **resolution}, now=now)
            out.append(rec_out)
    return out


# ================================================================== scoring

def score_forecasts(snapshots: list[dict], resolutions: list[dict]) -> dict:
    """Brier, log loss and calibration on resolved, non-annulled forecasts (last snapshot before close)."""
    latest = registry.latest_by_id(snapshots)
    res = {r["forecast_id"]: r for r in resolutions}
    scored = []
    for fid, r in res.items():
        if r["outcome"] == "annulled" or fid not in latest:
            continue
        f = latest[fid]
        if f["tier"] not in ("A", "B"):
            continue
        p, y = float(f["probability"]), int(r["outcome"])
        pc = min(max(p, 0.01), 0.99)
        base = f.get("baseline", {}).get("probability")
        scored.append({"forecast_id": fid, "p": p, "y": y, "brier": (p - y) ** 2,
                       "log_loss": -(y * math.log(pc) + (1 - y) * math.log(1 - pc)),
                       "baseline_brier": None if base is None else (float(base) - y) ** 2,
                       "tier": f["tier"], "horizon": f["horizon"], "category": f["category"]})

    def agg(rows):
        if not rows:
            return {"n": 0}
        n = len(rows)
        b = sum(r["brier"] for r in rows) / n
        base_rows = [r for r in rows if r["baseline_brier"] is not None]
        bb = sum(r["baseline_brier"] for r in base_rows) / len(base_rows) if base_rows else None
        return {"n": n, "brier": round(b, 4), "log_loss": round(sum(r["log_loss"] for r in rows) / n, 4),
                "baseline_brier": None if bb is None else round(bb, 4),
                "skill_vs_baseline": None if not bb else round(1 - b / bb, 3)}

    bins = []
    for lo in np.arange(0, 1.0, 0.1):
        hi = lo + 0.1
        rows = [r for r in scored if lo <= r["p"] < hi or (hi >= 1.0 and r["p"] == 1.0)]
        bins.append({"bin": f"{int(lo * 100)}–{int(hi * 100)}%", "n": len(rows),
                     "mean_forecast": round(float(np.mean([r["p"] for r in rows])), 3) if rows else None,
                     "observed_frequency": round(float(np.mean([r["y"] for r in rows])), 3) if rows else None})

    def group(key):
        keys = sorted({r[key] for r in scored})
        return {k: agg([r for r in scored if r[key] == k]) for k in keys}

    return {"overall": agg(scored), "by_tier": group("tier"), "by_horizon": group("horizon"),
            "by_category": group("category"), "calibration": bins, "min_sample_for_conclusions": 30,
            "scored": scored}
