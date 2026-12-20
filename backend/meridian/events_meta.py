"""Event metadata, independence clusters and effective sample size for the three-company study.

Why this exists: one news episode can produce several observations (one event, three companies; or three tariff
announcements in five weeks). Treating each observation as independent overstates how much history we have. Here:

  cluster      observations that share an event id, or belong to the same `group` within 30 days, or sit within 7 days
               of each other, count as ONE independent unit (union-find over events).
  effective N  the number of distinct clusters among a set of observations. Raw counts are always shown beside it.
  cluster mean the mean of the abnormal returns in one cluster. Bayesian updates and bootstrap intervals use one
               value per cluster, never one per observation.

This is a conservative rule of thumb, not a statistical test of independence. It cannot detect common macro shocks
that hit unrelated events on different days.
"""
from __future__ import annotations

from datetime import date
from functools import lru_cache

import numpy as np
import yaml

from meridian.paths import RESEARCH_DIR

GROUP_LINK_DAYS = 30
ANY_LINK_DAYS = 7
EVIDENCE_QUALITY = ("A", "B", "C")
EXPECTATION_STATUS = ("new", "partially_anticipated", "anticipated", "unknown")
MAGNITUDE_LEVELS = ("high", "medium", "low")
TIMING_BASIS = ("documented", "assumed")
REQUIRED_META = ("group", "country", "region", "mechanism", "magnitude", "geopolitics", "political", "timing_basis",
                 "expectations", "evidence_quality", "why", "afterwards")

# Mechanisms whose effects are comparable enough across companies to pool. Everything else is company-specific:
# an NVIDIA export-control rule is not evidence about Mercedes, and an earnings miss is not evidence about a tariff.
POOLABLE_CHANNELS = frozenset({"tariffs", "us_china_trade", "china_demand", "rates_valuation"})


@lru_cache(maxsize=1)
def meta() -> dict[str, dict]:
    data = yaml.safe_load((RESEARCH_DIR / "company_event_meta.yaml").read_text(encoding="utf-8"))
    return data["meta"]


@lru_cache(maxsize=1)
def candidates() -> dict[str, list[dict]]:
    data = yaml.safe_load((RESEARCH_DIR / "company_event_candidates.yaml").read_text(encoding="utf-8"))
    return data["candidates"]


def validate(events: list[dict], channels: dict) -> list[str]:
    problems = []
    m = meta()
    ids = {e["id"] for e in events}
    for e in events:
        x = m.get(e["id"])
        if x is None:
            problems.append(f"{e['id']}: no entry in company_event_meta.yaml")
            continue
        for k in REQUIRED_META:
            if k not in x:
                problems.append(f"{e['id']}: meta missing {k}")
        if x.get("evidence_quality") not in EVIDENCE_QUALITY:
            problems.append(f"{e['id']}: bad evidence_quality")
        if x.get("timing_basis") not in TIMING_BASIS:
            problems.append(f"{e['id']}: bad timing_basis")
        if (x.get("expectations") or {}).get("status") not in EXPECTATION_STATUS:
            problems.append(f"{e['id']}: bad expectations.status")
        if (x.get("magnitude") or {}).get("level") not in MAGNITUDE_LEVELS:
            problems.append(f"{e['id']}: bad magnitude.level")
        if x.get("mechanism") not in channels:
            problems.append(f"{e['id']}: unknown mechanism {x.get('mechanism')}")
        for c in x.get("secondary") or []:
            if c not in channels:
                problems.append(f"{e['id']}: unknown secondary mechanism {c}")
        allc = {c for spec in e["companies"].values() for c in spec["channels"]}
        if x.get("mechanism") not in allc:
            problems.append(f"{e['id']}: primary mechanism is not one of the event's channels")
    for k in m:
        if k not in ids:
            problems.append(f"meta for unknown event {k}")
    cand_ids = [c["id"] for lst in candidates().values() for c in lst]
    if len(cand_ids) != len(set(cand_ids)):
        problems.append("duplicate candidate id")
    for cid in cand_ids:
        if cid in ids:
            problems.append(f"candidate {cid} duplicates a verified event id")
    return problems


# ------------------------------------------------------------------ independence clusters

def _day(e: dict) -> date:
    d = e["date"]
    return d if isinstance(d, date) else date.fromisoformat(str(d))


@lru_cache(maxsize=1)
def clusters() -> dict[str, str]:
    """event id -> cluster id (the earliest event id in the cluster)."""
    from meridian import equity as E
    evs = sorted(E.events(), key=lambda e: (_day(e), e["id"]))
    parent = {e["id"]: e["id"] for e in evs}

    def find(a: str) -> str:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for i, a in enumerate(evs):
        for b in evs[i + 1:]:
            gap = (_day(b) - _day(a)).days
            if gap > GROUP_LINK_DAYS:
                break
            same_group = meta().get(a["id"], {}).get("group") == meta().get(b["id"], {}).get("group")
            if (same_group and gap <= GROUP_LINK_DAYS) or gap <= ANY_LINK_DAYS:
                parent[find(b["id"])] = find(a["id"])
    # label every cluster by its earliest member
    first = {}
    for e in evs:
        first.setdefault(find(e["id"]), e["id"])
    return {e["id"]: first[find(e["id"])] for e in evs}


def cluster_of(event_id: str) -> str:
    return clusters().get(event_id, event_id)


def effective_n(studies: list[dict]) -> int:
    return len({cluster_of(s["event_id"]) for s in studies})


def cluster_means(studies: list[dict], horizon: str, bench: str | None = None) -> list[float]:
    """One value per cluster: the mean abnormal return of that cluster's observations at a horizon."""
    from meridian import equity as E
    by: dict[str, list[float]] = {}
    for s in studies:
        vals = E.abnormal_values([s], horizon, bench)
        if vals:
            by.setdefault(cluster_of(s["event_id"]), []).append(vals[0])
    return [float(np.mean(v)) for _, v in sorted(by.items())]


def cluster_bootstrap_ci(values: list[float], level: float = 0.9, sims: int = 5000, seed: int = 20261220) -> dict | None:
    """Percentile bootstrap of the mean over clusters. With fewer than 4 clusters no interval is reported."""
    if len(values) < 4:
        return None
    rng = np.random.default_rng(seed)
    v = np.asarray(values, dtype=float)
    means = v[rng.integers(0, len(v), size=(sims, len(v)))].mean(axis=1)
    lo, hi = np.quantile(means, [(1 - level) / 2, 1 - (1 - level) / 2])
    return {"level": level, "low": round(float(lo), 2), "high": round(float(hi), 2), "clusters": len(v)}


def sample_sizes(studies: list[dict]) -> dict:
    return {"observations": len(studies), "events": len({s["event_id"] for s in studies}),
            "effective_independent": effective_n(studies)}


# ------------------------------------------------------------------ inventory

def inventory(studies: list[dict]) -> dict:
    """Counts the Phase 2 report needs, per company: candidates, verified events, usable price data, reference-class eligible."""
    from meridian import equity as E
    out = {}
    by_obs = {(s["event_id"], s["ticker"]): s for s in studies}
    for t in E.companies():
        cand = candidates().get(t, [])
        ev = [e for e in E.events() if t in e["companies"]]
        usable = [e for e in ev if (e["id"], t) in by_obs]
        eligible = []
        for e in usable:
            st = by_obs[(e["id"], t)]
            if (e["companies"][t]["direction"] in ("adverse", "favourable")
                    and meta()[e["id"]]["evidence_quality"] in ("A", "B")
                    and E.abnormal_values([st], "d1")):
                eligible.append(e)
        out[t] = {"research_candidates_unverified": len(cand), "verified_events": len(ev),
                  "with_usable_price_data": len(usable), "reference_class_eligible": len(eligible),
                  "eligible_clusters": len({cluster_of(e["id"]) for e in eligible}),
                  "excluded": [{"event_id": e["id"], "reason": _why_excluded(e, t, by_obs)} for e in ev
                               if e not in eligible]}
    return out


def _why_excluded(e: dict, t: str, by_obs: dict) -> str:
    if (e["id"], t) not in by_obs:
        return "no price history for the event window"
    if e["companies"][t]["direction"] not in ("adverse", "favourable"):
        return "direction is mixed, so it cannot join a directional class"
    if meta()[e["id"]]["evidence_quality"] == "C":
        return "sources disagree (evidence quality C)"
    return "no abnormal return available at the next-session horizon"
