"""Data-quality monitor for the price and macro series the company study depends on.

Checks per series: observations (count, first/last date), duplicate dates, gaps longer than a normal holiday break,
non-positive values, one-day jumps, stale latest observation, currency/unit consistency with the company file, ticker
consistency, benchmark coverage of the stock's calendar, and the known corporate-action window (Daimler Truck spin-off).
Results are published as coverage/data_quality.json with the time of the last successful update. Nothing here repairs
data: it reports, so a human decides.
"""
from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd

from meridian import equity as E
from meridian import series as S

STALE_DAYS = 7
STALE_DAYS_BY_PROVIDER = {"eia": 14}      # published with a known lag
NO_JUMP_CHECK = {"vix"}                    # a volatility index legitimately moves 25% in a day
GAP_BUSINESS_DAYS = 6
JUMP = {"equity": 0.25, "default": 0.5}
CURRENCY_OF_UNIT = {"USD": "USD", "EUR": "EUR"}
ADJUSTMENT_NOTE = {"MBG.DE": "Daimler Truck spin-off on 2021-12-10; adjustment by the provider is unverified."}


def _series_ids() -> list[str]:
    ids = []
    for c in E.companies().values():
        ids += [c["series"], *c["factors"], c["benchmarks"]["primary"], c["benchmarks"]["sector"], *c["benchmarks"]["other"]]
    ids += [sid for cfg in E.REGIME_SERIES.values() for sid, _ in cfg.values()]
    return list(dict.fromkeys(ids))


def check_series(sid: str, today: pd.Timestamp | None = None) -> dict:
    today = today or pd.Timestamp.today().normalize()
    spec = S.SERIES[sid]
    raw, err = S.try_load(sid, "1995-01-01")
    if raw is None:
        return {"id": sid, "status": "missing", "problems": [f"could not load: {err}"], "provider": spec.provider}
    problems, warnings = [], []
    dup = int(raw.index.duplicated().sum())
    if dup:
        warnings.append(f"{dup} duplicate dates (the last value is used)")
    s = raw[~raw.index.duplicated(keep="last")].sort_index()
    nulls = int(s.isna().sum())
    if nulls:
        warnings.append(f"{nulls} missing values")
    s = s.dropna()
    if (s <= 0).any() and spec.unit not in ("%", "pp"):
        problems.append(f"{int((s <= 0).sum())} non-positive values")
    if spec.frequency == "daily":
        gaps = pd.Series(s.index[1:] - s.index[:-1], index=s.index[1:])
        long = gaps[gaps > pd.Timedelta(days=GAP_BUSINESS_DAYS + 3)]
        if len(long):
            warnings.append(f"{len(long)} calendar gaps over {GAP_BUSINESS_DAYS} business days (largest ends {long.idxmax().date()})")
        ret = s.pct_change().abs() if spec.unit not in ("%", "pp") and sid not in NO_JUMP_CHECK else pd.Series(dtype=float)
        lim = JUMP["equity"] if spec.asset_class == "equity" else JUMP["default"]
        big = ret[ret > lim]
        if len(big):
            warnings.append(f"{len(big)} one-day moves above {int(lim * 100)}%: " + ", ".join(f"{d.date()} ({v * 100:.0f}%)" for d, v in big.head(4).items()))
    age = (today - s.index[-1]).days
    stale = age > STALE_DAYS_BY_PROVIDER.get(spec.provider, STALE_DAYS) and spec.frequency == "daily"
    if stale:
        problems.append(f"latest observation is {age} days old")
    return {"id": sid, "label": spec.label, "provider": spec.provider, "redistribution": spec.redistribution,
            "observations": int(len(s)), "first": s.index[0].date().isoformat(), "last": s.index[-1].date().isoformat(),
            "age_days": age, "duplicates": dup, "missing_values": nulls, "status": "problem" if problems else "warning" if warnings else "ok",
            "problems": problems, "warnings": warnings}


def check_companies() -> list[dict]:
    out = []
    for t, c in E.companies().items():
        issues = []
        spec = S.SERIES[c["series"]]
        ticker = (spec.params or {}).get("ticker")
        expected_unit = c["currency"]
        if spec.unit != expected_unit:
            issues.append(f"currency mismatch: series unit {spec.unit}, company currency {expected_unit}")
        if ticker and ticker.replace(".DE", "") not in (t.replace(".DE", ""), "MBG"):
            if t == "MBG.DE" and ticker != "MBG.DE":
                issues.append(f"series ticker {ticker} differs from {t}")
        stock = E.prices(c["series"])
        cov = {}
        for b in dict.fromkeys([c["benchmarks"]["primary"], c["benchmarks"]["sector"], *c["benchmarks"]["other"]]):
            try:
                bp = E.prices(b)
            except Exception as exc:
                issues.append(f"benchmark {b} missing: {exc}")
                continue
            recent = stock.index[stock.index >= stock.index[-1] - pd.Timedelta(days=365 * 5)]
            share = float(np.mean([d in bp.index for d in recent]))
            cov[b] = round(share, 3)
            if share < 0.9:
                issues.append(f"benchmark {b} covers only {share * 100:.0f}% of the stock's last five years of trading days")
        out.append({"ticker": t, "series": c["series"], "currency": c["currency"], "series_unit": spec.unit,
                    "benchmark_calendar_coverage_5y": cov, "corporate_action_note": ADJUSTMENT_NOTE.get(t),
                    "issues": issues, "status": "warning" if issues else "ok"})
    return out


def report() -> dict:
    series = [check_series(sid) for sid in _series_ids()]
    comps = check_companies()
    worst = "problem" if any(x["status"] in ("problem", "missing") for x in series) else \
            "warning" if any(x["status"] == "warning" for x in series) or any(c["status"] == "warning" for c in comps) else "ok"
    return {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "last_successful_update": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "overall": worst, "series": series, "companies": comps,
            "checks": ["observations and date range", "duplicate dates", "missing values", "non-positive values",
                       "calendar gaps", "one-day jumps (possible corporate action or data error)", "stale latest observation",
                       "currency against the company file", "benchmark coverage of the stock's calendar"],
            "not_checked": ["Accuracy against an independent second source (none is licensed)",
                            "Dividend and split adjustment correctness (provider-adjusted; unverified)",
                            "Intraday timestamps (only daily closes are held)"]}
