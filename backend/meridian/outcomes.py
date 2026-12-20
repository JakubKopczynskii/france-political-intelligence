"""Outcome verification: match incoming stories to pending predictions and append evaluation records.

Original forecasts are never touched; every decision is a new `evaluation` record with its evidence.

Status rules (precise):
  occurred                 a story of the target category, about the company, published inside the window, in a different
                           episode from the trigger, verified = official source OR at least two independent publishers
  partially_occurred       verified story whose mechanism matches the target but whose direction could not be determined
  inconclusive             a matching story exists but only one publisher reports it, or the story is ambiguous: needs review
  not_observed_by_expiry   the window ended with no verified match. This is NOT proof the event did not occur. The record says
                           whether coverage was adequate (heartbeats on at least 80% of the window's days and most feeds up) and
                           whether the category is one an official feed would carry; only then is the forecast `scorable`
  cancelled_or_invalidated set by a review, never by this module
Only information published at or before `now` is used, and the outcome's publication time is stored separately from the time we
learned it, so later reporting cannot change what was knowable when the forecast was made.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from meridian import ledger as L
from meridian import newsseq as N

MIN_COVERAGE_SHARE = 0.8


def _tokens(title: str) -> set:
    import re
    return {w for w in re.findall(r"[a-z]{4,}", title.lower())}


def _same_episode(trigger: dict, story: dict) -> bool:
    a, b = _tokens(trigger.get("title", "")), _tokens(story["title"])
    jac = len(a & b) / len(a | b) if a | b else 0
    return story["id"] == trigger.get("story_id") or jac >= 0.5 or story.get("classification", {}).get("novelty", {}).get("status") == "repeat"


def coverage(ledger: L.Ledger, start: str, end: str, company: str) -> dict:
    hb = [h for h in ledger.of_type("heartbeat") if start[:10] <= h["day"] <= end[:10]]
    days = max(1, (datetime.fromisoformat(end) - datetime.fromisoformat(start)).days)
    ok = [h for h in hb if h["feeds_total"] and h["feeds_ok"] / h["feeds_total"] >= 0.7]
    share = len(ok) / days
    return {"heartbeat_days": len(ok), "window_days": days, "share": round(share, 2),
            "adequate": share >= MIN_COVERAGE_SHARE, "stories_seen": sum(h["stories_by_company"].get(company, 0) for h in hb)}


def _matches(pred: dict, story: dict) -> list[dict]:
    out = []
    for c in story["classification"]["companies"]:
        if c["ticker"] != pred["company"] or c["relevance"] < 0.4:
            continue
        if pred["target"] == "scenario_set":
            if c["category"]:
                out.append({"category": c["category"], "exact": True, "company_cls": c})
        elif c["category"] == pred["target"]:
            out.append({"category": c["category"], "exact": True, "company_cls": c})
        elif c["category"] is None and c["mechanism"] and any(
                N.category_of(c["mechanism"], d) == pred["target"] for d in ("adverse", "favourable", "mixed")):
            out.append({"category": None, "exact": False, "company_cls": c})
    return out


def evaluate(ledger: L.Ledger, stories: list[dict], now: datetime | None = None) -> dict:
    """Evaluate every pending or inconclusive prediction against the stories. Appends evaluation records only."""
    now = now or datetime.now(timezone.utc)
    now_s = L.now_iso(now)
    rows = ledger.rows()
    counts = {"checked": 0, "evaluated": 0, "unchanged": 0}
    for pid, pred in ledger.predictions().items():
        st = ledger.latest_status(pid, rows)
        if st["status"] in ("occurred", "partially_occurred", "not_observed_by_expiry", "cancelled_or_invalidated"):
            continue
        counts["checked"] += 1
        start, expiry = pred["forecast_start"], pred["forecast_expiry"]
        found = []
        for s in stories:
            if not (start <= s["published_at"] <= min(expiry, now_s)) or _same_episode(pred["trigger"], s):
                continue
            for m in _matches(pred, s):
                n_pub = 1 + len(s.get("verification", {}).get("also_reported_by", []))
                found.append({"story": s, "match": m, "verified": s["source_kind"] == "official" or n_pub >= 2, "publishers": n_pub})
        found.sort(key=lambda f: f["story"]["published_at"])
        verified = [f for f in found if f["verified"]]
        new = None
        if verified:
            f = verified[0]
            exact = f["match"]["exact"]
            new = {"status": "occurred" if exact else "partially_occurred",
                   "evidence": [{"story_id": f["story"]["id"], "title": f["story"]["title"], "url": f["story"]["url"], "publisher": f["story"]["publisher"],
                                 "published_at": f["story"]["published_at"], "publishers": f["publishers"], "source_kind": f["story"]["source_kind"]}],
                   "outcome_known_at": now_s, "notes": "Verified by an official source or at least two independent publishers.",
                   "extra": {"outcome_category": f["match"]["category"], "event_date_identified": False}}
        elif found:
            f = found[0]
            new = {"status": "inconclusive", "evidence": [{"story_id": f["story"]["id"], "title": f["story"]["title"], "url": f["story"]["url"],
                                                           "publisher": f["story"]["publisher"], "published_at": f["story"]["published_at"], "publishers": f["publishers"]}],
                   "outcome_known_at": None, "notes": "A matching story exists but only one publisher reports it. Needs review; not counted as occurred.",
                   "extra": {"needs_review": True, "outcome_category": f["match"]["category"]}}
        elif now_s > expiry:
            cov = coverage(ledger, start, expiry, pred["company"])
            assessable = pred["target"] == "scenario_set" or N.categories().get(pred["target"], {}).get("absence_assessable", False)
            scorable = cov["adequate"] and assessable
            new = {"status": "not_observed_by_expiry", "evidence": [], "outcome_known_at": now_s,
                   "notes": ("Window ended with no verified match. This does not prove the development did not occur. "
                             + ("Coverage was adequate, so the forecast is scored as not reported." if scorable else
                                "Coverage or category does not support treating absence as evidence: not scored.")),
                   "extra": {"outcome_category": "none_catalogued" if pred["target"] == "scenario_set" else None, "scorable": scorable,
                             "category_absence_assessable": assessable}, "coverage": cov}
        if not new:
            counts["unchanged"] += 1
            continue
        if st["record"] and st["record"]["status"] == new["status"] and \
                [e.get("story_id") for e in st["record"]["evidence"]] == [e.get("story_id") for e in new["evidence"]]:
            counts["unchanged"] += 1
            continue
        ledger.add_evaluation(pid, new["status"], new["evidence"], None, new["outcome_known_at"], "rules-v1 deterministic matching",
                              new["notes"], new.get("coverage"), new.get("extra"), now)
        counts["evaluated"] += 1
    return counts
