"""
Company stock analytics for NVDA, AAPL and MBG.DE.

Everything numerical here is computed from market data. Nothing is typed in and no language model is involved.

1. Event studies   what each stock and its benchmarks did around verified dated events (research/company_events.yaml).
2. Baselines       unconditional return distributions (block bootstrap) for every requested horizon: Tier C.
3. Reference classes and Bayesian updating from comparable events: Tier B only with enough observations, else Tier D.
4. Factor models   company-specific sensitivities with confidence intervals and a stability check.
5. Backtests       walk-forward tests of the baseline and of the reference-class estimate against simple baselines.

Conventions (also published on the methodology page)
  - Prices are Yahoo adjusted closes (splits and dividends), in the stock's own currency. Currencies are never mixed.
  - Event day = first trading day on which the news could be traded on, using the company's own exchange calendar.
    After-close news moves to the next trading day; weekend or holiday news also moves to the next trading day.
  - Base price = close of the trading day before the event day.
  - Trading-day windows end at the close of the event day (d0) or 1, 2, 3, 5 trading days later.
  - Calendar windows end at the last close on or before event day + N calendar days.
  - Abnormal return = stock return − beta × benchmark return, beta estimated by OLS on daily returns in the 250
    trading days that end 10 trading days before the base date (no information from the event window).
  - Excess return = stock return − benchmark return (beta of 1).
"""
from __future__ import annotations

import math
from datetime import date
from functools import lru_cache

import numpy as np
import pandas as pd
import yaml

from meridian import markets as M
from meridian import series as S
from meridian.paths import RESEARCH_DIR

TRADING_WINDOWS = [0, 1, 2, 3, 5, 10, 30]                  # d0 = event day; others = trading days after the event day
CALENDAR_WINDOWS = [7, 14, 30, 60, 90, 180, 365]
HORIZON_TRADING_DAYS = {"d1": 1, "d2": 2, "d3": 3, "d5": 5, "c7": 5, "c14": 10, "c30": 21, "c60": 41, "c90": 62,
                        "c180": 124, "c270": 186, "c365": 252}
HORIZON_LABEL = {"d1": "Next trading day", "d2": "2 trading days", "d3": "3 trading days", "d5": "5 trading days",
                 "c7": "7 calendar days", "c14": "14 calendar days", "c30": "30 calendar days",
                 "c60": "60 calendar days", "c90": "90 calendar days", "c180": "180 calendar days",
                 "c270": "270 calendar days", "c365": "365 calendar days"}
EST_DAYS, EST_GAP, MIN_EST = 250, 10, 120
MIN_CLASS_FOR_TIER_B = 8
MIN_FOR_BAYES = 3
N_SIMS, BLOCK, LOOKBACK = 20000, 10, 1250
SEED = 20261220


# ------------------------------------------------------------------ research data

@lru_cache(maxsize=1)
def companies() -> dict[str, dict]:
    out = {}
    for p in sorted((RESEARCH_DIR / "companies").glob("*.yaml")):
        c = yaml.safe_load(p.read_text(encoding="utf-8"))
        out[c["ticker"]] = c
    return out


@lru_cache(maxsize=1)
def channels() -> dict[str, dict]:
    data = yaml.safe_load((RESEARCH_DIR / "company_channels.yaml").read_text(encoding="utf-8"))
    return {c["id"]: c for c in data["channels"]}


@lru_cache(maxsize=1)
def events() -> list[dict]:
    data = yaml.safe_load((RESEARCH_DIR / "company_events.yaml").read_text(encoding="utf-8"))
    return data["events"]


def validate_research() -> list[str]:
    """Problems in the research files. Empty means valid."""
    problems = []
    ch, co = channels(), companies()
    for t, c in co.items():
        if c["series"] not in S.SERIES:
            problems.append(f"{t}: unknown series {c['series']}")
        for f in c["factors"] + [c["benchmarks"]["primary"], c["benchmarks"]["sector"], *c["benchmarks"]["other"]]:
            if f not in S.SERIES:
                problems.append(f"{t}: unknown series {f}")
        for x in c["exposures"]:
            if x["channel"] not in ch:
                problems.append(f"{t}: unknown channel {x['channel']}")
            for ev in x["evidence"]:
                if ev["status"] not in ("verified_primary", "verified_secondary", "to_verify"):
                    problems.append(f"{t}: bad evidence status {ev['status']}")
    seen = set()
    for e in events():
        if e["id"] in seen:
            problems.append(f"duplicate event id {e['id']}")
        seen.add(e["id"])
        if len(e.get("sources", [])) < 2 and not any("apple.com" in s["url"] for s in e.get("sources", [])):
            problems.append(f"{e['id']}: fewer than two sources")
        for t, spec in e["companies"].items():
            if t not in co:
                problems.append(f"{e['id']}: unknown company {t}")
            if spec["timing"] not in ("pre_market", "intraday", "after_close"):
                problems.append(f"{e['id']}: bad timing {spec['timing']}")
            for c in spec["channels"]:
                if c not in ch:
                    problems.append(f"{e['id']}: unknown channel {c}")
    from meridian import events_meta as EM
    problems += EM.validate(events(), ch)
    return problems


# ------------------------------------------------------------------ prices

def prices(series_id: str, start: str = "1995-01-01") -> pd.Series:
    s, err = S.try_load(series_id, start)
    if s is None:
        raise RuntimeError(f"{series_id}: {err}")
    return s[~s.index.duplicated(keep="last")].sort_index()


def _pct(x: float | None) -> float | None:
    return None if x is None or not np.isfinite(x) else round(float(x) * 100, 2)


# ------------------------------------------------------------------ event study

REGIME_SERIES = {
    # point-in-time conditions that matter for each company; only data up to and including the day is used
    "NVDA": {"rate": ("us_10y", "us_10y_pct"), "curve": ("us_2y", "us_2y_pct"), "vol": ("vix", "vix"),
             "equity": ("ndx", "ndx_1y_pct"), "market": ("spx", "spx_1y_pct"), "sector": ("sox", "sox_1y_pct")},
    "AAPL": {"rate": ("us_10y", "us_10y_pct"), "curve": ("us_2y", "us_2y_pct"), "vol": ("vix", "vix"),
             "equity": ("ndx", "ndx_1y_pct"), "market": ("spx", "spx_1y_pct"), "sector": ("sox", "sox_1y_pct")},
    "MBG.DE": {"rate": ("de_10y", "de_10y_pct"), "curve": ("ea_10y_aaa", "ea_10y_aaa_pct"), "vol": ("vix", "vix"),
               "equity": ("dax", "dax_1y_pct"), "market": ("stoxx600", "stoxx600_1y_pct"), "sector": ("exv5", "exv5_1y_pct"),
               "fx": ("eurusd", "eurusd_1y_pct"), "energy": ("brent", "brent_1y_pct")},
}
LEVEL_KEYS = {"us_10y_pct", "us_2y_pct", "de_10y_pct", "ea_10y_aaa_pct", "vix"}


def regime_for(ticker: str, day: pd.Timestamp | None = None) -> dict:
    """Company-specific point-in-time market regime. Levels for yields and VIX, trailing 1-year change (%) for prices.
    Nothing after `day` is read, so it can describe a past event without look-ahead. Missing series are left out."""
    out, latest = {}, None
    for _, (sid, key) in REGIME_SERIES[ticker].items():
        try:
            s = prices(sid)
        except Exception:
            continue
        s = s[s.index <= day] if day is not None else s
        if not len(s):
            continue
        latest = s.index[-1] if latest is None or s.index[-1] > latest else latest
        if key in LEVEL_KEYS:
            out[key] = round(float(s.iloc[-1]), 2)
        elif len(s) > 260:
            out[key] = _pct(s.iloc[-1] / s.iloc[-253] - 1)
    out["as_of"] = latest.date().isoformat() if latest is not None else None
    return out


def regime(day: pd.Timestamp | None = None) -> dict:
    """Generic US conditions (kept for backward compatibility): US 10-year yield, VIX and the S&P 500's trailing year."""
    out = {}
    for key, sid in (("us_10y_pct", "us_10y"), ("vix", "vix")):
        s = prices(sid)
        s = s[s.index <= day] if day is not None else s
        out[key] = round(float(s.iloc[-1]), 2) if len(s) else None
    spx = prices("spx")
    spx = spx[spx.index <= day] if day is not None else spx
    if len(spx) > 260:
        out["spx_1y_pct"] = _pct(spx.iloc[-1] / spx.iloc[-253] - 1)
    out["as_of"] = (spx.index[-1] if len(spx) else pd.NaT).date().isoformat()
    return out


def locate(idx: pd.DatetimeIndex, event_date, timing: str) -> int | None:
    """Position of the event day in the trading calendar `idx`, or None if there is no such day or no earlier close."""
    d = pd.Timestamp(event_date)
    pos = int(idx.searchsorted(d))
    if pos < len(idx) and idx[pos] == d and timing == "after_close":
        pos += 1
    if pos >= len(idx) or pos < 1:
        return None
    return pos


def market_model(r_stock: pd.Series, r_bench: pd.Series, base_pos: int) -> dict | None:
    """OLS of daily stock returns on daily benchmark returns, using only data before the event window."""
    end = base_pos - EST_GAP
    start = end - EST_DAYS + 1
    if start < 1:
        return None
    df = pd.concat([r_stock.iloc[start:end + 1], r_bench.iloc[start:end + 1]], axis=1, keys=["y", "x"]).dropna()
    if len(df) < MIN_EST:
        return None
    fit = M.ols(df["y"].to_numpy(), df[["x"]].to_numpy())
    se = math.sqrt(max(fit["cov"][1, 1], 0.0))
    return {"alpha_daily": float(fit["beta"][0]), "beta": float(fit["beta"][1]), "beta_se": se, "r2": float(fit["r2"]),
            "n": int(fit["n"]), "start": df.index[0].date().isoformat(), "end": df.index[-1].date().isoformat()}


def _end_position(idx: pd.DatetimeIndex, day: pd.Timestamp, calendar_days: int) -> int | None:
    target = day + pd.Timedelta(days=calendar_days)
    if idx[-1] < target - pd.Timedelta(days=4):    # data ends before the window does
        return None
    return int(idx.searchsorted(target, side="right")) - 1


def event_timing(ticker: str, event: dict) -> tuple[object, str, str]:
    """(date, timing, source). A documented first-public timestamp (with timezone) wins over the coarse label."""
    from meridian import events_meta as EM, sessions
    ts = (EM.meta().get(event["id"], {}).get("timestamps") or {}).get("first_public_time")
    if ts:
        from datetime import datetime
        d, t = sessions.timing_for(ticker, datetime.fromisoformat(str(ts)))
        return d, t, "documented_timestamp"
    return event["date"], event["companies"][ticker]["timing"], "label"


def event_study(ticker: str, event: dict) -> dict | None:
    """Observed reaction of one company to one event. None when the price history does not cover it."""
    co = companies()[ticker]
    spec = event["companies"][ticker]
    px = prices(co["series"])
    idx = px.index
    event_date, timing, timing_source = event_timing(ticker, event)
    pos = locate(idx, event_date, timing)
    if pos is None:
        return None
    base = pos - 1
    day = idx[pos]
    bench_ids = [co["benchmarks"]["primary"], co["benchmarks"]["sector"], *co["benchmarks"]["other"]]
    bench = {}
    for b in dict.fromkeys(bench_ids):
        try:
            bench[b] = prices(b).reindex(idx, method="ffill")
        except Exception:
            continue
    r = px.pct_change()
    models = {}
    for b, bp in bench.items():
        if bp.iloc[base - 1:base + 1].isna().any():
            continue
        mm = market_model(r, bp.pct_change(), base)
        if mm:
            models[b] = mm

    def window(end_pos: int | None) -> dict | None:
        if end_pos is None or end_pos < pos:
            return None
        ret = px.iloc[end_pos] / px.iloc[base] - 1
        out = {"stock": _pct(ret), "benchmarks": {}, "excess": {}, "abnormal": {}}
        for b, bp in bench.items():
            if np.isnan(bp.iloc[base]) or np.isnan(bp.iloc[end_pos]):
                continue
            br = bp.iloc[end_pos] / bp.iloc[base] - 1
            out["benchmarks"][b] = _pct(br)
            out["excess"][b] = _pct(ret - br)
            if b in models:
                out["abnormal"][b] = _pct(ret - models[b]["beta"] * br)
        return out

    trading = {f"d{k}" if k == 0 else f"t{k}": window(pos + k if pos + k < len(idx) else None) for k in TRADING_WINDOWS}
    calendar = {f"c{n}": window(_end_position(idx, day, n)) for n in CALENDAR_WINDOWS}

    # anticipation: what the stock did BEFORE the first tradable session (previous session and previous 5 sessions).
    # A large move here means part of the news may already have been priced, or that the news leaked.
    def lead(k: int) -> dict | None:
        a = base - k
        if a < 0:
            return None
        ret = px.iloc[base] / px.iloc[a] - 1
        out = {"stock": _pct(ret), "benchmarks": {}, "excess": {}, "abnormal": {}}
        for b, bp in bench.items():
            if np.isnan(bp.iloc[base]) or np.isnan(bp.iloc[a]):
                continue
            br = bp.iloc[base] / bp.iloc[a] - 1
            out["benchmarks"][b] = _pct(br)
            out["excess"][b] = _pct(ret - br)
            if b in models:
                out["abnormal"][b] = _pct(ret - models[b]["beta"] * br)
        return out

    anticipation = {"pre1": lead(1), "pre5": lead(5)}

    # volatility, drawdown, recovery
    pre = r.iloc[max(1, base - 59):base + 1].dropna()
    post = r.iloc[pos:pos + 60].dropna()
    end90 = _end_position(idx, day, 90)
    dd = {}
    if end90 is not None:
        seg = px.iloc[pos:end90 + 1] / px.iloc[base] - 1
        trough_date = seg.idxmin()
        dd = {"max_drawdown": _pct(min(0.0, seg.min())), "max_runup": _pct(max(0.0, seg.max())),
              "trough_date": trough_date.date().isoformat() if seg.min() < 0 else None}
        if seg.min() < 0:
            after = px.loc[trough_date:]
            back = after[after >= px.iloc[base]]
            dd["recovery_days"] = int((back.index[0] - trough_date).days) if len(back) else None
            dd["recovered"] = bool(len(back))
        else:
            dd["recovery_days"], dd["recovered"] = 0, True

    # path normalised to 100 at the base close
    ks = list(range(-10, 61)) + list(range(65, 261, 5))
    path = []
    for k in ks:
        p = pos + k
        if 0 <= p < len(idx):
            row = {"k": k, "date": idx[p].date().isoformat(), "stock": round(float(px.iloc[p] / px.iloc[base] * 100), 2)}
            for b, bp in bench.items():
                if not np.isnan(bp.iloc[p]) and not np.isnan(bp.iloc[base]):
                    row[b] = round(float(bp.iloc[p] / bp.iloc[base] * 100), 2)
            path.append(row)
    flags = []
    window_r = r.iloc[max(1, pos - 10):min(len(r), pos + 261)].abs()
    if len(window_r) and window_r.max() > 0.35:
        flags.append(f"Largest one-day move in the window is {window_r.max() * 100:.0f}%: check for a data or corporate-action error.")
    if idx[min(pos + 260, len(idx) - 1)] < day + pd.Timedelta(days=360):
        flags.append("Price history ends before the 365-day window does.")
    if ticker == "MBG.DE" and pos - 10 <= int(idx.searchsorted(pd.Timestamp("2021-12-10"))) <= pos + 260:
        flags.append("Window spans the Daimler Truck spin-off (10 December 2021); the data provider's adjustment for it is unverified.")
    return {"event_id": event["id"], "ticker": ticker, "event_date": str(event["date"]),
            "event_day": day.date().isoformat(), "base_date": idx[base].date().isoformat(),
            "timing": timing, "timing_source": timing_source, "shifted": bool(day != pd.Timestamp(event["date"])),
            "kind": event["kind"], "direction": spec["direction"], "channels": spec["channels"],
            "benchmarks": list(bench), "market_models": {b: {k: (round(v, 4) if isinstance(v, float) else v)
                                                              for k, v in m.items()} for b, m in models.items()},
            "windows": {**trading, **calendar}, "anticipation": anticipation,
            "volatility": {"pre_60d_annualised": _pct(pre.std() * math.sqrt(252)) if len(pre) > 20 else None,
                           "post_60d_annualised": _pct(post.std() * math.sqrt(252)) if len(post) > 20 else None},
            "drawdown": dd, "regime": regime(idx[base]), "regime_company": regime_for(ticker, idx[base]), "path": path, "data_flags": flags}


def all_event_studies() -> list[dict]:
    out = []
    for e in events():
        for t in e["companies"]:
            try:
                st = event_study(t, e)
            except Exception as exc:        # a missing price series must not hide the others
                st = None
                print(f"[equity] {e['id']} {t}: {type(exc).__name__}: {exc}")
            if st:
                out.append(st)
    return out


# ------------------------------------------------------------------ reference classes and Bayesian update

def summarise(values: list[float]) -> dict | None:
    v = np.array([x for x in values if x is not None and np.isfinite(x)], dtype=float)
    if not len(v):
        return None
    return {"n": int(len(v)), "mean": round(float(v.mean()), 2), "median": round(float(np.median(v)), 2),
            "min": round(float(v.min()), 2), "max": round(float(v.max()), 2),
            "share_negative": round(float((v < 0).mean()), 2),
            "sd": round(float(v.std(ddof=1)), 2) if len(v) > 1 else None}


def primary_benchmark(ticker: str) -> str:
    return companies()[ticker]["benchmarks"]["primary"]


def abnormal_values(studies: list[dict], horizon: str, bench: str | None = None) -> list[float]:
    """Abnormal returns at a horizon; each study uses its own company's primary benchmark unless one is given."""
    out = []
    for s in studies:
        w = s["windows"].get(_window_key(horizon))
        v = (w or {}).get("abnormal", {}).get(bench or primary_benchmark(s["ticker"]))
        if v is not None:
            out.append(v)
    return out


def _window_key(horizon: str) -> str:
    return {"d1": "d0", "d2": "t1", "d3": "t2", "d5": "t5", "d10": "t10", "d30": "t30"}.get(horizon, horizon)   # next trading day = event day


def bayes_update(obs: list[float], prior_sd: float, noise_sd: float) -> dict:
    """Normal prior N(0, prior_sd²) on the mean effect; each observation ~ N(effect, noise_sd²). Percent units."""
    n = len(obs)
    prec = 1 / prior_sd ** 2 + n / noise_sd ** 2
    mean = (sum(obs) / noise_sd ** 2) / prec
    return {"prior_mean": 0.0, "prior_sd": round(prior_sd, 2), "likelihood_sd": round(noise_sd, 2), "n": n,
            "posterior_mean": round(mean, 2), "posterior_sd": round(math.sqrt(1 / prec), 2)}


def reference_class(ticker: str, channel_ids: list[str], direction: str, studies: list[dict],
                    kind: str | None = None) -> dict:
    """Comparable past observations: the company's own, and pooled across companies.

    Pooling is limited to channels where the mechanism is comparable across companies
    (events_meta.POOLABLE_CHANNELS). Company-specific channels such as export controls or EV policy are never pooled."""
    from meridian import events_meta as EM
    own = [s for s in studies if s["ticker"] == ticker and s["direction"] == direction
           and set(s["channels"]) & set(channel_ids)]
    poolable = set(channel_ids) & EM.POOLABLE_CHANNELS
    pooled = [s for s in studies if s["direction"] == direction and (kind is None or s["kind"] == kind)
              and set(s["channels"]) & poolable] if poolable else list(own)
    return {"own": own, "pooled": pooled, "poolable_channels": sorted(poolable)}


def tier_for(n_own: int, n_pooled: int) -> tuple[str, str]:
    """Tier from EFFECTIVE independent counts (clusters), not raw observations."""
    if n_own >= MIN_CLASS_FOR_TIER_B:
        return "B", "own"
    if n_pooled >= MIN_CLASS_FOR_TIER_B:
        return "B", "pooled"
    return "D", "none"


def benchmark_sensitivity(studies: list[dict], horizon: str = "d1") -> dict:
    """How much the abnormal return changes when the benchmark is swapped for a less contaminated one."""
    rows = []
    for s in studies:
        co = companies()[s["ticker"]]
        prim = co["benchmarks"]["primary"]
        w = (s["windows"].get(_window_key(horizon)) or {}).get("abnormal") or {}
        alts = {b: v for b, v in w.items() if b != prim and v is not None}
        if w.get(prim) is None or not alts:
            continue
        rows.append({"event_id": s["event_id"], "ticker": s["ticker"], "primary": w[prim],
                     "alternatives": alts, "max_gap_pp": round(max(abs(v - w[prim]) for v in alts.values()), 2)})
    gaps = [r["max_gap_pp"] for r in rows]
    return {"horizon": horizon, "n": len(rows), "median_gap_pp": round(float(np.median(gaps)), 2) if gaps else None,
            "max_gap_pp": max(gaps) if gaps else None, "rows": rows}


def window_sensitivity(studies: list[dict], bench: str | None = None) -> dict:
    """Median and spread of abnormal returns across the alternative event windows, per company."""
    keys = ["d0", "t1", "t2", "t3", "t5", "t10", "t30", "c90"]
    out = {}
    for t in companies():
        sub = [s for s in studies if s["ticker"] == t]
        row = {}
        for k in keys:
            vals = []
            for s in sub:
                v = ((s["windows"].get(k) or {}).get("abnormal") or {}).get(bench or primary_benchmark(t))
                if v is not None:
                    vals.append(abs(v))
            row[k] = {"n": len(vals), "median_abs_abnormal": round(float(np.median(vals)), 2) if vals else None}
        out[t] = row
    return out


# ------------------------------------------------------------------ baseline distribution (Tier C)

def _joint_returns(ticker: str) -> tuple[pd.DataFrame, float]:
    co = companies()[ticker]
    px = prices(co["series"])
    bp = prices(co["benchmarks"]["primary"]).reindex(px.index, method="ffill")
    df = pd.concat([px.pct_change(), bp.pct_change()], axis=1, keys=["s", "b"]).dropna().iloc[-LOOKBACK:]
    beta = float(np.polyfit(df["b"].iloc[-EST_DAYS:], df["s"].iloc[-EST_DAYS:], 1)[0])
    return df, beta


def _simulate(df: pd.DataFrame, h: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Cumulative stock and benchmark returns over h days from a block bootstrap of joint daily returns."""
    n = len(df)
    blocks = math.ceil(h / BLOCK)
    starts = rng.integers(0, n - BLOCK, size=(N_SIMS, blocks))
    idx = (starts[:, :, None] + np.arange(BLOCK)).reshape(N_SIMS, -1)[:, :h]
    s = df["s"].to_numpy()[idx]
    b = df["b"].to_numpy()[idx]
    return np.prod(1 + s, axis=1) - 1, np.prod(1 + b, axis=1) - 1


def _dist(x: np.ndarray) -> dict:
    q = np.quantile(x, [0.05, 0.25, 0.5, 0.75, 0.95])
    tail = x[x <= q[0]]
    return {"mean": _pct(x.mean()), "median": _pct(q[2]), "p5": _pct(q[0]), "p25": _pct(q[1]), "p75": _pct(q[3]),
            "p95": _pct(q[4]), "prob_positive": round(float((x > 0).mean()), 3),
            "expected_shortfall_5": _pct(tail.mean()) if len(tail) else None}


def baseline(ticker: str) -> dict:
    """Unconditional distribution of the stock's return, the benchmark's return and the abnormal return."""
    df, beta = _joint_returns(ticker)
    rng = np.random.default_rng(SEED)
    out = {}
    for key, h in HORIZON_TRADING_DAYS.items():
        s, b = _simulate(df, h, rng)
        ab = s - beta * b
        out[key] = {"label": HORIZON_LABEL[key], "trading_days": h, "stock": _dist(s), "benchmark": _dist(b),
                    "abnormal": _dist(ab), "abnormal_no_drift": _dist(ab - ab.mean())}
    drift = float((1 + (df["s"] - beta * df["b"]).mean()) ** 252 - 1)
    return {"ticker": ticker, "tier": "C", "beta": round(beta, 3), "sample_days": len(df),
            "sample_abnormal_drift_annual_pct": _pct(drift),
            "sample_start": df.index[0].date().isoformat(), "sample_end": df.index[-1].date().isoformat(),
            "benchmark": companies()[ticker]["benchmarks"]["primary"], "simulations": N_SIMS, "block_days": BLOCK,
            "method": ("Block bootstrap (10-day blocks) of the last 1,250 trading days of joint stock and benchmark returns. "
                       "It describes how this stock usually moves over each horizon. It is NOT a forecast of the effect of any "
                       "particular news item. The centre of long horizons largely reflects whether the stock beat or lagged its benchmark over the "
                       "sample; 'abnormal_no_drift' removes that. Trading-day equivalents: 7 calendar days = 5, 14 = 10, 30 = 21, 60 = 41, 90 = 62, "
                       "180 = 124, 270 = 186, 365 = 252."),
            "horizons": out}


# ------------------------------------------------------------------ factor model

def factor_report(ticker: str, today: date | None = None) -> dict:
    """Company-specific sensitivities over non-overlapping 20-trading-day windows, with a split-sample stability check."""
    co = companies()[ticker]
    today = today or date.today()
    factors = co["factors"]
    start = f"{today.year - M.FACTOR_YEARS - 1}-01-01"
    loaded = {f: prices(f, start) for f in [co["series"], *factors]}
    cal = loaded[co["series"]].index
    cal = cal[cal >= pd.Timestamp(today.year - M.FACTOR_YEARS, today.month, 1)]
    idx = cal[::M.FACTOR_WINDOW]
    fx = pd.concat({f: M._window_changes(loaded[f], S.SERIES[f], idx) for f in factors}, axis=1)
    y = M._window_changes(loaded[co["series"]], S.SERIES[co["series"]], idx)
    df = pd.concat([y.rename("y"), fx], axis=1).dropna()
    if len(df) < 40:
        return {"ticker": ticker, "available": False, "error": f"only {len(df)} observations"}

    def fit(d: pd.DataFrame) -> dict:
        res = M.ols(d["y"].to_numpy(), d[factors].to_numpy())
        se = np.sqrt(np.diag(res["cov"]))
        return {"beta": res["beta"][1:], "se": se[1:], "r2": res["r2"], "n": res["n"], "resid_sd": res["resid_sd"]}

    full = fit(df)
    half = len(df) // 2
    first, second = fit(df.iloc[:half]), fit(df.iloc[half:])
    coefs = []
    for i, f in enumerate(factors):
        b, se = float(full["beta"][i]), float(full["se"][i])
        coefs.append({"factor": f, "label": S.SERIES[f].label, "unit": M.unit_label(S.SERIES[f]),
                      "beta": round(b, 3), "ci90": [round(b - 1.64 * se, 3), round(b + 1.64 * se, 3)],
                      "t": round(b / se, 2) if se > 0 else None,
                      "first_half": round(float(first["beta"][i]), 3), "second_half": round(float(second["beta"][i]), 3),
                      "stable_sign": bool(np.sign(first["beta"][i]) == np.sign(second["beta"][i])),
                      "significant": bool(abs(b) > 1.64 * se)})
    return {"ticker": ticker, "available": True, "rationale": co["factor_rationale"].strip(), "n": full["n"],
            "r2": round(full["r2"], 3), "residual_sd_pct": round(full["resid_sd"], 2),
            "sample_start": df.index[0].date().isoformat(), "sample_end": df.index[-1].date().isoformat(),
            "window_days": M.FACTOR_WINDOW, "coefficients": coefs,
            "r2_first_half": round(first["r2"], 3), "r2_second_half": round(second["r2"], 3),
            "limitations": ["Correlation, not causation: a coefficient says how the stock moved with a factor, not why.",
                            "Coefficients for factors that are correlated with each other are unstable.",
                            "Overlap in time with unusual periods (2020, 2022) can dominate small samples.",
                            "Yields are in basis points per 20-day window; volatility in index points."]}


# ------------------------------------------------------------------ backtests

def backtest_baseline(ticker: str, since: str = "2012-01-01", step: int = 21) -> dict:
    """Walk-forward test of the Tier C distribution: how often does reality land inside its intervals?"""
    co = companies()[ticker]
    px = prices(co["series"])
    out = {}
    for key in ("d1", "d5", "c30", "c90", "c180", "c365"):
        h = HORIZON_TRADING_DAYS[key]
        inside90 = inside50 = n = 0
        pin, pin_zero, abs_model, abs_zero, abs_mean = 0.0, 0.0, 0.0, 0.0, 0.0
        qs = np.array([0.05, 0.25, 0.5, 0.75, 0.95])
        origins = range(max(LOOKBACK, int(px.index.searchsorted(pd.Timestamp(since)))), len(px) - h, step)
        for o in origins:
            hist = px.iloc[o - LOOKBACK:o + 1]
            rets = (hist.shift(-h) / hist - 1).dropna().to_numpy()
            if len(rets) < 200:
                continue
            q = np.quantile(rets, qs)
            real = px.iloc[o + h] / px.iloc[o] - 1
            n += 1
            inside90 += q[0] <= real <= q[4]
            inside50 += q[1] <= real <= q[3]
            pin += float(np.mean([max(a * (real - qq), (a - 1) * (real - qq)) for a, qq in zip(qs, q)]))
            pin_zero += float(np.mean([max(a * real, (a - 1) * real) for a in qs]))
            abs_model += abs(real - q[2])
            abs_zero += abs(real)
            abs_mean += abs(real - rets.mean())
        if n:
            out[key] = {"label": HORIZON_LABEL[key], "origins": n, "effective_independent": max(1, int(n * step / h)),
                        "coverage_90": round(inside90 / n, 3), "coverage_50": round(inside50 / n, 3),
                        "pinball_model": round(pin / n * 100, 3), "pinball_zero_return": round(pin_zero / n * 100, 3),
                        "mae_median_pct": round(abs_model / n * 100, 2), "mae_zero_pct": round(abs_zero / n * 100, 2),
                        "mae_hist_mean_pct": round(abs_mean / n * 100, 2)}
    return {"ticker": ticker, "since": since, "origin_step_days": step, "horizons": out,
            "reading": ("Coverage should be close to 0.90 and 0.50. Pinball loss and MAE are compared with a zero-return "
                        "forecast; the model must be lower to add value. Overlapping windows make long horizons much less "
                        "independent than the origin count suggests.")}


def backtest_reference_class(studies: list[dict]) -> dict:
    """Walk-forward test of the event-conditional estimate: predict each event from earlier comparable events only."""
    obs = sorted(studies, key=lambda s: s["event_day"])
    rows = {}
    for key in ("d1", "d5", "c30"):
        preds, actual, zero_err, model_err, hit = [], [], 0.0, 0.0, 0
        n = 0
        for s in obs:
            b = primary_benchmark(s["ticker"])
            prior = [p for p in obs if pd.Timestamp(p["event_day"]) + pd.Timedelta(days=370) < pd.Timestamp(s["event_day"])
                     and p["direction"] == s["direction"] and p["kind"] == s["kind"]]
            vals = abnormal_values(prior, key)
            a = ((s["windows"].get(_window_key(key)) or {}).get("abnormal") or {}).get(b)
            if len(vals) < MIN_FOR_BAYES or a is None:
                continue
            pred = float(np.median(vals))
            n += 1
            model_err += abs(a - pred)
            zero_err += abs(a)
            hit += int(np.sign(pred) == np.sign(a))
        rows[key] = {"label": HORIZON_LABEL[key], "n_predictions": n,
                     "mae_model_pct": round(model_err / n, 2) if n else None,
                     "mae_zero_pct": round(zero_err / n, 2) if n else None,
                     "directional_accuracy": round(hit / n, 2) if n else None,
                     "beats_zero_baseline": (model_err < zero_err) if n else None}
    total = sum(r["n_predictions"] for r in rows.values())
    verdict = "insufficient_sample" if max((r["n_predictions"] for r in rows.values()), default=0) < 30 else "evaluated"
    return {"horizons": rows, "verdict": verdict,
            "reading": ("Each event is predicted only from earlier events of the same kind and direction that ended at least "
                        "370 days before it. With fewer than 30 predictions nothing can be validated: the numbers describe "
                        "the test, they do not support a claim of skill."),
            "total_predictions": total}


@lru_cache(maxsize=1)
def fundamentals() -> dict:
    """Medium and long-term drivers and company disclosures (research/company_fundamentals.yaml). Descriptive only."""
    return yaml.safe_load((RESEARCH_DIR / "company_fundamentals.yaml").read_text(encoding="utf-8"))["companies"]
