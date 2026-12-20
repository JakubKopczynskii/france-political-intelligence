"""Historical news sequences and transition statistics.

Turns the verified event catalogue into per-company timelines of taxonomy categories, then estimates, for a trigger
category T and a target category X, how often a catalogued development of category X followed within W days.

What this can and cannot say (read before using any number):
  * The catalogue holds notable, verified events, not every development. A target "occurred" only if a catalogued event of that
    category follows; a target "did not occur" means no catalogued follow-up, NOT that nothing happened. Estimates are therefore
    probabilities of a CATALOGUED / REPORTED development, never of the underlying reality.
  * One episode is one trigger: triggers and follow-ups in the same independence cluster (events_meta) never count for each other.
  * Right-censoring: a trigger whose window has not closed by the as-of date is censored there (Kaplan-Meier), never counted as a miss.
  * `as_of` removes every event after that date, so backtests cannot see the future.
  * Grades are about sample size only: insufficient < 5 independent triggers <= experimental < 12 <= provisional. None is "validated".
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd
import yaml
from scipy import stats

from meridian import equity as E
from meridian import events_meta as EM
from meridian.paths import RESEARCH_DIR

MIN_TRIGGERS = 5
PROVISIONAL_TRIGGERS = 12
WINDOWS_DAYS = {"24h": 1, "7d": 7, "30d": 30, "90d": 90, "180d": 180}
SUPPORTED_WINDOWS = ("7d", "30d", "90d", "180d")   # catalogue dates have one-day resolution: 24h is not testable
SEQUENCE_POOLABLE = frozenset({"tariffs", "us_china_trade", "china_demand", "guidance_earnings"})   # judgement, see PHASE2 docs
MODEL_VERSION = "nextnews-km-jeffreys-v1"


@lru_cache(maxsize=1)
def taxonomy() -> dict:
    return yaml.safe_load((RESEARCH_DIR / "news_taxonomy.yaml").read_text(encoding="utf-8"))


def categories() -> dict[str, dict]:
    return {c["id"]: c for c in taxonomy()["categories"]}


def category_of(mechanism: str, direction: str | None) -> str | None:
    for r in taxonomy()["rules"]:
        mech = r["mechanism"] if isinstance(r["mechanism"], list) else [r["mechanism"]]
        dirs = r.get("direction")
        dirs = None if dirs is None else (dirs if isinstance(dirs, list) else [dirs])
        if mechanism in mech and (dirs is None or direction in dirs):
            return r["category"]
    return None


def validate() -> list[str]:
    problems = []
    cats = categories()
    for r in taxonomy()["rules"]:
        if r["category"] not in cats:
            problems.append(f"taxonomy rule points at unknown category {r['category']}")
    for t, seg in taxonomy()["segments"].items():
        if t not in E.companies():
            problems.append(f"taxonomy segments: unknown company {t}")
        for m in seg:
            if m not in E.channels():
                problems.append(f"taxonomy segments: unknown mechanism {m}")
    for o in observations():
        if o["category"] is None:
            problems.append(f"{o['event_id']} {o['ticker']}: no taxonomy category for {o['mechanism']}/{o['direction']}")
    return problems


@lru_cache(maxsize=1)
def observations() -> list[dict]:
    """One row per (event, company), ordered by date, with taxonomy category, cluster and data-quality notes."""
    rows = []
    for e in E.events():
        meta = EM.meta()[e["id"]]
        fp = (meta.get("first_public") or {}).get("date")
        when = pd.Timestamp(fp or e["date"])
        for t, spec in e["companies"].items():
            mech = meta["mechanism"] if meta["mechanism"] in spec["channels"] else spec["channels"][0]
            rows.append({"event_id": e["id"], "ticker": t, "date": when, "title": e["title"], "mechanism": mech,
                         "direction": spec["direction"], "category": category_of(mech, spec["direction"]),
                         "cluster": EM.cluster_of(e["id"]), "role": spec["role"], "group": meta["group"],
                         "evidence_quality": meta["evidence_quality"], "timing_basis": meta["timing_basis"],
                         "first_public_documented": bool(fp)})
    return sorted(rows, key=lambda r: (r["date"], r["event_id"], r["ticker"]))


def catalogue_end() -> pd.Timestamp:
    return max(o["date"] for o in observations())


def sequences(ticker: str | None = None) -> list[dict]:
    """Chains of related developments: events sharing a group, in date order, with gaps and a completeness status."""
    by_group: dict[str, list[dict]] = {}
    for o in observations():
        if ticker is None or o["ticker"] == ticker:
            by_group.setdefault(o["group"], []).append(o)
    out = []
    for g, rows in by_group.items():
        steps, seen = [], set()
        for o in rows:
            if (o["event_id"]) in seen:
                continue
            seen.add(o["event_id"])
            steps.append(o)
        if len(steps) < 2:
            continue
        out.append({"group": g, "tickers": sorted({s["ticker"] for s in steps}),
                    "steps": [{"event_id": s["event_id"], "date": s["date"].date().isoformat(), "title": s["title"], "category": s["category"],
                               "gap_days": None if i == 0 else int((s["date"] - steps[i - 1]["date"]).days),
                               "evidence_quality": s["evidence_quality"]} for i, s in enumerate(steps)],
                    "data_quality": {"status": "catalogue_selected",
                                     "note": "Only verified, notable events are catalogued. Intermediate developments may be missing, so gaps are upper bounds on the true spacing."}})
    return sorted(out, key=lambda s: s["steps"][0]["date"])


# ------------------------------------------------------------------ transition estimates

def _triggers(ticker: str, trigger_cat: str | None, trigger_mech: str | None, pooled: bool) -> list[dict]:
    """One trigger per independence cluster (the earliest), for the company or pooled across companies."""
    sel = [o for o in observations() if (pooled or o["ticker"] == ticker)
           and ((trigger_cat is None) or o["category"] == trigger_cat)
           and ((trigger_mech is None) or o["mechanism"] == trigger_mech)]
    first: dict[tuple, dict] = {}
    for o in sel:
        first.setdefault((o["cluster"], o["ticker"] if not pooled else o["ticker"]), o)
    return list(first.values())


def _time_to(trigger: dict, target: str, as_of: pd.Timestamp) -> tuple[float, int]:
    """(days, 1) to the first catalogued target-category event of the same company after the trigger, in a different cluster and
    not after `as_of`; else (days to as_of, 0): censored."""
    for o in observations():
        if (o["ticker"] == trigger["ticker"] and o["category"] == target and o["date"] > trigger["date"]
                and o["cluster"] != trigger["cluster"] and o["date"] <= as_of):
            return float((o["date"] - trigger["date"]).days), 1
    return float((as_of - trigger["date"]).days), 0


def km_survival(times: list[float], events: list[int], at: float) -> float:
    s, n = 1.0, len(times)
    order = sorted(set(t for t, e in zip(times, events) if e and t <= at))
    for t in order:
        d = sum(1 for tt, e in zip(times, events) if e and tt == t)
        at_risk = sum(1 for tt in times if tt >= t)
        s *= 1 - d / at_risk
    return s


def estimate(ticker: str, target: str, window_days: int, trigger_cat: str | None = None, trigger_mech: str | None = None,
             pooled: bool = False, as_of: pd.Timestamp | None = None) -> dict:
    """P(a catalogued `target` development within `window_days` | trigger). Kaplan-Meier with Jeffreys smoothing."""
    as_of = as_of if as_of is not None else catalogue_end()
    trig = [t for t in _triggers(ticker, trigger_cat, trigger_mech, pooled) if t["date"] < as_of]
    times, events = [], []
    for t in trig:
        d, e = _time_to(t, target, as_of)
        times.append(d)
        events.append(e)
    # triggers whose window has closed or whose event has occurred are fully informative at this window
    informative = [(d, e) for d, e in zip(times, events) if e and d <= window_days or d >= window_days]
    n = len(informative)
    surv = km_survival(times, events, window_days) if times else 1.0
    k_eff = n * (1 - surv)
    grade = "insufficient" if n < MIN_TRIGGERS else "experimental" if n < PROVISIONAL_TRIGGERS else "provisional"
    out = {"n_triggers": len(trig), "n_informative": n, "n_events_in_window": sum(1 for d, e in informative if e and d <= window_days),
           "grade": grade, "pooled": pooled}
    if n >= 1:
        a, b = k_eff + 0.5, n - k_eff + 0.5
        out.update({"probability": float((a) / (a + b)),
                    "interval_90": [float(stats.beta.ppf(0.05, a, b)), float(stats.beta.ppf(0.95, a, b))],
                    "km_raw": float(1 - surv)})
    gaps = sorted(d for d, e in zip(times, events) if e and d <= 180)      # only follow-ups inside the longest supported window
    out["time_to_event"] = ({"n": len(gaps), "median_days": float(np.median(gaps)), "p25": float(np.percentile(gaps, 25)),
                             "p75": float(np.percentile(gaps, 75)), "min": gaps[0], "max": gaps[-1]} if len(gaps) >= 3 else None)
    return out


def round_probability(p: float) -> float:
    """Reported precision: nearest 5 points, never below 5% or above 95% (no sample here supports finer or more extreme)."""
    return float(min(0.95, max(0.05, round(p / 0.05) * 0.05)))


def baseline_unconditional(ticker: str, target: str, window_days: int, as_of: pd.Timestamp | None = None) -> dict:
    """Any catalogued event of the company as the trigger (ignores what the news was)."""
    return estimate(ticker, target, window_days, None, None, False, as_of)


def first_event_distribution(ticker: str, trigger_cat: str | None, trigger_mech: str | None, window_days: int,
                             pooled: bool = False, as_of: pd.Timestamp | None = None) -> dict | None:
    """Mutually exclusive, exhaustive outcomes for the FIRST catalogued development within the window (or none).
    Triggers still inside their window are excluded (censored); Dirichlet(0.5) smoothing; sums to 1."""
    as_of = as_of if as_of is not None else catalogue_end()
    trig = [t for t in _triggers(ticker, trigger_cat, trigger_mech, pooled) if t["date"] + pd.Timedelta(days=window_days) <= as_of]
    if len(trig) < MIN_TRIGGERS:
        return None
    counts = {c: 0 for c in categories()}
    none = 0
    for t in trig:
        nxt = [o for o in observations() if o["ticker"] == t["ticker"] and o["date"] > t["date"] and o["cluster"] != t["cluster"]
               and o["date"] <= t["date"] + pd.Timedelta(days=window_days) and o["date"] <= as_of]
        if nxt:
            counts[nxt[0]["category"]] += 1
        else:
            none += 1
    keys = [c for c, v in counts.items() if v > 0]
    obs = {**{c: counts[c] for c in keys}, "none_catalogued": none}
    n = sum(obs.values())
    # smoothing adds 0.5 to every listed outcome, including ones never seen but plausible: only observed ones are listed
    sm = {k: v + 0.5 for k, v in obs.items()}
    tot = sum(sm.values())
    return {"window_days": window_days, "n_triggers": n, "counts": obs, "probabilities": {k: v / tot for k, v in sm.items()},
            "grade": "experimental" if n < PROVISIONAL_TRIGGERS else "provisional",
            "note": "'none_catalogued' means no catalogued follow-up, not that nothing happened. Categories never seen after this trigger are not listed."}
