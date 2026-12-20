"""
Build every public dataset as static JSON for the frontend.

    cd backend && python -m meridian.publish            # full run (fetch, model, register, publish)
    cd backend && python -m meridian.publish --offline  # rebuild from cached downloads only

Writes frontend/public/data/**. Raw values of `derived_only` series are never written.
Appends to forecasts/registry.jsonl and forecasts/resolutions.jsonl (append-only).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import shutil
import sys
import traceback
from datetime import date, datetime, timezone
from pathlib import Path

from meridian import fetch, forecasting, markets, news, registry, research
from meridian import series as S
from meridian.paths import PUBLIC_DATA_DIR, RESEARCH_DIR

import yaml

DISCLAIMER = ("Research and educational tool. Not investment advice. Probabilities are model or reference-class "
              "estimates with stated methods; historical parallels describe mechanisms, not predetermined outcomes.")


def _clean(obj):
    """Make data JSON-safe: NaN/inf -> None, dates -> ISO strings."""
    if isinstance(obj, float):
        return None if math.isnan(obj) or math.isinf(obj) else obj
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if hasattr(obj, "item"):  # numpy scalars
        return _clean(obj.item())
    return obj


def write(rel: str, data) -> None:
    path = PUBLIC_DATA_DIR / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_clean(data), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def _case_card(c: dict) -> dict:
    return {"slug": c["slug"], "title": c["title"], "period": c["period"], "era": c["era"], "regions": c["regions"],
            "summary": c["summary"], "evidence": c["evidence_overall"], "review": c["review"],
            "mechanisms": c["mechanisms"], "start_year": c["period"]["start"]["year"],
            "end_year": c["period"]["end"]["year"]}


def build_history(theme_matches: dict[str, list[dict]]) -> None:
    mech = research.mechanisms()
    bib = research.bibliography()
    cases = research.cases()
    from services.story_analysis import media
    write("history/index.json", {"cases": [{**_case_card(c), "image": media().get(c["slug"], {}).get("image")}
                                            for c in cases],
                                  "mechanisms": list(mech["items"].values()), "families": mech["families"],
                                  "matching_method": research.MATCHING_DOC})
    for c in cases:
        cited = sorted({cid for sec in c["sections"].values() for cid in sec["citations"]} |
                       {f["citation"] for f in c.get("key_facts", [])})
        related = [{"theme": t, **m} for t, ms in theme_matches.items() for m in ms if m["case"] == c["slug"]]
        write(f"history/cases/{c['slug']}.json", {
            **c, "section_labels": dict(research.CASE_SECTIONS), **media().get(c["slug"], {}),
            "references": [bib[cid] for cid in cited],
            "mechanism_details": [{**mech["items"][m["id"]], "role": m["role"]} for m in c["mechanisms"]],
            "attribute_labels": {k: research.attributes()["attributes"][k]["values"][v]
                                 for k, v in c.get("attributes", {}).items()},
            "related_themes": related,
        })


def analyse_official(intel: dict) -> None:
    from meridian.paths import BACKEND_DIR
    from services import story_analysis
    story_analysis.analyse_stories(intel["stories"], BACKEND_DIR.parent / "data" / "story_cache.json")


def build_news_evolution(intel: dict, cov: dict, studies: list[dict], baselines: dict) -> dict:
    """Next-news predictions, ledger bookkeeping, outcome checks, track record and backtest. Never edits existing ledger records."""
    from meridian import bigcycle as BC
    from meridian import ledger as LG
    from meridian import newsclass as NC
    from meridian import newsseq as NS
    from meridian import nextnews as NN
    from meridian import outcomes as OC
    from meridian import prediction_eval as PE

    now = datetime.now(timezone.utc)
    ledger = LG.Ledger()
    by_story: dict[str, list] = {}
    notes: list[str] = []
    gen = {"created": 0, "already_recorded": 0, "updated": 0, "entries": []}
    try:
        feeds = intel.get("feeds", [])
        per_company = {t: sum(1 for s in cov["stories"] if any(r["ticker"] == t for r in s["relevance"])) for t in E_companies()}
        ledger.add_heartbeat(now.date().isoformat(), per_company, sum(1 for f in feeds if f.get("ok")), len(feeds), now)
    except Exception as exc:                      # a bookkeeping failure must not stop publishing
        notes.append(f"heartbeat failed: {type(exc).__name__}: {exc}")
    try:
        gen = NN.generate(cov["stories"], studies, baselines, ledger, now)
    except Exception as exc:
        notes.append(f"generation failed: {type(exc).__name__}: {exc}")
    preds = ledger.predictions()
    for e in gen["entries"]:
        rows = []
        for pid in e["prediction_ids"] + e["linked_existing"]:
            p = preds.get(pid)
            if p:
                rows.append({"id": pid, "target": p["target"], "label": p["target_label"], "horizon": p["horizon"], "probability": p["probability"],
                             "interval_90": p.get("interval_90"), "confidence": p["grades"]["confidence"], "explanation": p["explanation"],
                             "linked": pid in e["linked_existing"], "impact_status": (p.get("conditional_market_impact") or {}).get("status")})
        by_story.setdefault(e["story_id"], []).append({"ticker": e["ticker"], "status": e["status"], "reason": e["reason"], "trigger_label": e["trigger_label"],
                                                       "n_independent_triggers": e["n_independent_triggers"], "pooled": e["pooled"], "predictions": rows,
                                                       "scenario_id": e["scenario_id"], "scenario": e["scenario"]})
    eval_counts = {}
    try:
        eval_counts = OC.evaluate(ledger, cov["stories"], now)
    except Exception as exc:                      # evaluation can fail without touching any forecast
        notes.append(f"evaluation failed: {type(exc).__name__}: {exc}")
    rows = ledger.rows()
    problems = ledger.verify(rows)
    track = PE.track_record(ledger)
    backtest = PE.backtest()
    bc = BC.build()
    situations = {t: NC.situation(t, cov["stories"], now, bc) for t in E_companies()}
    briefs = {t: NC.brief(t, situations[t], cov["stories"], now) for t in E_companies()}
    for t, b in briefs.items():          # what to monitor next: the highest-probability open binary forecasts for this company
        open_p = sorted((p for p in ledger.predictions().values() if p["company"] == t and p["target"] != "scenario_set" and ledger.latest_status(p["prediction_id"], rows)["status"] == "pending"),
                        key=lambda p: -(ledger.latest_probability(p["prediction_id"], rows)["probability"] or 0))
        b["monitor"] = [{"prediction_id": p["prediction_id"], "label": p["target_label"], "horizon": p["horizon"]} for p in open_p[:2]]
        if b["monitor"]:
            b["summary"] += " Next developments to monitor: " + "; ".join(f"{m['label'][0].lower() + m['label'][1:]} (within {m['horizon']})" for m in b["monitor"]) + "."
    for s in cov["stories"]:
        if s["id"] not in by_story:
            imp = s["importance"]["score"]
            nov = s["classification"].get("novelty", {}).get("status")
            top_rel = max((r["score"] for r in s["relevance"]), default=0)
            if nov == "repeat":
                code, text = "repeat", "This story repeats earlier coverage, so no new forecast is created from it."
            elif imp < NN.CONFIG["min_importance"]:
                code, text = "below_threshold", f"The story is below the importance threshold for forecasts ({NN.CONFIG['min_importance']}; this one scores {imp})."
            elif top_rel < NN.CONFIG["min_relevance"]:
                code, text = "weak_link", "The link to the three companies is too weak to base a forecast on."
            else:
                code, text = "not_generated", "No forecast was generated for this story in the latest run."
            s["next_news_skipped"] = {"code": code, "text": text}
    detail = {}
    for pid, p in ledger.predictions().items():
        detail[pid] = {**p, "updates": [r for r in ledger.of_type("update", rows) if r["prediction_id"] == pid],
                       "evaluations": [r for r in ledger.of_type("evaluation", rows) + ledger.of_type("review", rows) if r["prediction_id"] == pid],
                       "status": ledger.latest_status(pid, rows)["status"], "latest": ledger.latest_probability(pid, rows)}
    write("coverage/predictions.json", {"generated_at": now.isoformat(timespec="seconds"), "predictions": detail,
                                        "ledger": {"records": len(rows), "problems": problems, "head_hash": rows[-1]["hash"] if rows else None,
                                                   "heartbeat_days": len(ledger.of_type("heartbeat", rows)),
                                                   "model_versions": [{k: r[k] for k in ("name", "version", "config_hash", "description", "created_at")} for r in ledger.of_type("model_version", rows)]}})
    write("coverage/next_news.json", {
        "generated_at": now.isoformat(timespec="seconds"), "model_version": NN.MODEL_VERSION, "caveat": NN.CAVEAT,
        "situations": situations, "briefs": briefs, "taxonomy": {"version": NS.taxonomy()["version"], "categories": NS.categories()},
        "sequences": NS.sequences(), "track_record": track, "backtest": backtest,
        "generation": {k: v for k, v in gen.items() if k != "entries"}, "evaluation": eval_counts, "notes": notes,
        "ledger_problems": problems, "windows": CONFIG_WINDOWS(),
        "statement_kinds": ["confirmed_fact", "reported_claim", "analyst_interpretation", "model_hypothesis", "predicted_development"]})
    return {"by_story": by_story}


def E_companies():
    from meridian import equity as E
    return list(E.companies())


def CONFIG_WINDOWS():
    from meridian import newsseq as NS
    return {k: v for k, v in NS.WINDOWS_DAYS.items()}


def build_coverage(intel: dict) -> dict:
    """NVDA / AAPL / MBG.DE: event studies, baselines, factor models, backtests and the relevant news."""
    from meridian import coverage as C
    from meridian import bigcycle as BC
    from meridian import dataquality as DQ
    from meridian import equity as E
    from meridian import events_meta as EM
    from meridian import forecast_validation as FV

    problems = E.validate_research() + BC.validate()
    if problems:
        raise RuntimeError("company research invalid: " + "; ".join(problems[:5]))
    studies = E.all_event_studies()
    baselines = {t: E.baseline(t) for t in E.companies()}
    factors = {t: E.factor_report(t) for t in E.companies()}
    bt_base = {t: E.backtest_baseline(t) for t in E.companies()}
    bt_ref = E.backtest_reference_class(studies)
    walk = FV.run(studies)
    dq = DQ.report()
    write("coverage/data_quality.json", dq)
    write("coverage/bigcycle.json", BC.build())
    cov = C.build(intel["stories"], studies, baselines)
    news_evolution = build_news_evolution(intel, cov, studies, baselines)
    for s in cov["stories"]:
        s["next_news"] = news_evolution["by_story"].get(s["id"], [])
    channels = E.channels()
    write("coverage/stories.json", {"generated_at": cov["generated_at"], "regime_now": cov["regime_now"],
                                    "stories": cov["stories"], "impacts": cov["impacts"],
                                    "channels": {k: {"label": v["label"], "kind": v["kind"]} for k, v in channels.items()},
                                    "scenarios": C.scenarios(), "disclaimer": DISCLAIMER})
    by_event: dict[str, dict] = {}
    for e in E.events():
        by_event[e["id"]] = {"id": e["id"], "date": str(e["date"]), "title": e["title"], "kind": e["kind"],
                             "meta": {k: v for k, v in EM.meta()[e["id"]].items()}, "cluster": EM.cluster_of(e["id"]),
                             "summary": e["summary"].strip(), "context": e["context"], "confounders": e.get("confounders", []),
                             "limits": e.get("limits", []), "sources": e["sources"], "observations": []}
    for s in studies:
        by_event[s["event_id"]]["observations"].append(s)
    write("coverage/events.json", {"events": sorted(by_event.values(), key=lambda x: x["date"], reverse=True),
                                   "windows": {"trading": E.TRADING_WINDOWS, "calendar": E.CALENDAR_WINDOWS},
                                   "conventions": E.__doc__})
    comp = {}
    for t, c in E.companies().items():
        comp[t] = {"ticker": t, "name": c["name"], "exchange": c["exchange"], "currency": c["currency"],
                   "summary": c["summary"].strip(), "benchmarks": c["benchmarks"], "image": C.image_for([], t),
                   "exposures": [{**x, "channel_label": channels[x["channel"]]["label"]} for x in c["exposures"]],
                   "unknown": c.get("not_exposed_or_unknown", []),
                   "events": [s["event_id"] for s in studies if s["ticker"] == t],
                   "baseline": baselines[t], "factors": factors[t], "fundamentals": E.fundamentals()[t],
                   "forecast_history": {"entries": 0, "note": "No equity forecast has been registered. The registry only holds macro forecasts; "
                                                              "company forecasts will not be registered until the validation tests in this section pass."}}
    write("coverage/companies.json", {"companies": comp, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    counts = {t: sum(1 for s in studies if s["ticker"] == t) for t in E.companies()}
    write("coverage/validation.json", {
        "baseline_backtests": bt_base, "reference_class_backtest": bt_ref, "walk_forward": walk, "observations": counts,
        "distinct_events": len({s["event_id"] for s in studies}),
        "sample_sizes": {**EM.sample_sizes(studies), "by_company": {t: EM.sample_sizes([s for s in studies if s["ticker"] == t]) for t in E.companies()}},
        "inventory": EM.inventory(studies),
        "clusters": {c: [e for e, x in EM.clusters().items() if x == c] for c in sorted(set(EM.clusters().values()))},
        "benchmark_sensitivity": {h: E.benchmark_sensitivity(studies, h) for h in ("d1", "t5")},
        "window_sensitivity": E.window_sensitivity(studies),
        "data_quality_overall": dq["overall"],
        "data": {"last_price_dates": {t: E.prices(E.companies()[t]["series"]).index[-1].date().isoformat() for t in E.companies()},
                 "flags": [{"event_id": s["event_id"], "ticker": s["ticker"], "flags": s["data_flags"]} for s in studies if s["data_flags"]],
                 "notes": ["Prices are Yahoo Finance adjusted closes in local currency (unofficial source, prototype grade).",
                           "NVDA's one-day move on 2026-11-23 (+31.5%) was checked against several news reports and is real.",
                           "The S&P 500 contains NVDA and AAPL, so market-adjusted returns understate their own news effect slightly."]},
        "tiers": {"A": "Validated out of sample. No model qualifies yet.", "B": "Reference-class estimate from at least 8 independent comparable events.",
                  "C": "Unconditional statistical baseline: how the stock usually moves. Not a forecast of any news item.",
                  "D": "Descriptive only: past comparable events are shown, no number is forecast."},
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    return {"stories": len(cov["stories"]), "events": len(by_event), "observations": len(studies)}


def build_themes(intel: dict, forecasts_latest: list[dict]) -> dict[str, list[dict]]:
    themes = research.themes()
    cases = {c["slug"]: c for c in research.cases()}
    matches_by_theme = {}
    index = []
    for t in themes:
        matches = research.matches_for_theme(t)
        matches_by_theme[t["slug"]] = matches
        indicators = [{**markets.board_entry(i["series"]), "why": i["why"]} for i in t.get("indicators", [])]
        spreads = [markets.spread_entry(sp) for sp in t.get("spreads", [])]
        es = markets.event_study(t["event_study"])
        fm = markets.factor_model(t["factor_model"], t["scenarios"])
        comparison = markets.compare_models(es, fm)
        stories = [s for s in intel["stories"] if t["slug"] in s["themes"]][:12]
        fc = [f for f in forecasts_latest if f.get("theme") == t["slug"]]
        enriched_matches = [{**m, "case_card": _case_card(cases[m["case"]])} for m in matches]
        mech_items = research.mechanisms()["items"]
        doc = {**t, "mechanism_details": [{**mech_items[m["id"]], "role": m["role"]} for m in t["mechanisms"]],
               "indicators_live": indicators, "spreads_live": spreads, "event_study_result": es,
               "factor_model_result": fm, "model_comparison": comparison, "historical_matches": enriched_matches,
               "stories": stories, "forecasts": fc}
        write(f"themes/{t['slug']}.json", doc)
        index.append({"slug": t["slug"], "title": t["title"], "short_title": t.get("short_title", t["title"]),
                      "regions": t["regions"], "at_a_glance": t["at_a_glance"],
                      "top_match": enriched_matches[0] if enriched_matches else None,
                      "n_stories": len([s for s in intel["stories"] if t["slug"] in s["themes"]]),
                      "n_forecasts": len(fc), "indicators": [
                          {k: i.get(k) for k in ("id", "label", "value", "unit", "change_1m", "change_unit",
                                                 "last_date", "stale", "available", "redistribution")}
                          for i in indicators[:3]],
                      "spreads": [{k: s.get(k) for k in ("id", "label", "value_bp", "percentile_5y", "available")}
                                  for s in spreads],
                      "scenarios": {k: {"name": v["name"], "likelihood": v["likelihood"]}
                                    for k, v in t["scenarios"].items()}})
    write("themes/index.json", {"themes": index})
    return matches_by_theme


def build_markets() -> None:
    groups = {"equity": "Equity indices", "rates": "Government bonds and policy rates", "fx": "Currencies",
              "commodity": "Commodities", "macro": "Inflation"}
    entries = [markets.board_entry(sid) for sid in S.SERIES]
    impact = []
    for t in research.themes():
        doc = json.loads((PUBLIC_DATA_DIR / "themes" / f"{t['slug']}.json").read_text(encoding="utf-8"))
        fm = doc["factor_model_result"]
        es = doc["event_study_result"]
        hist = {a["asset"]: a["summary"].get("20d") for a in es["assets"]}
        rows = []
        for a in (fm.get("assets") or []):
            if not a.get("available"):
                continue
            rows.append({"asset": a["asset"], "label": a["label"], "unit": a["unit"],
                         "scenarios": {k: v for k, v in a["impacts"].items()},
                         "historical_20d": hist.get(a["asset"]), "r2": a["r2"]})
        impact.append({"theme": t["slug"], "title": t["title"], "event_label": es["label"],
                       "scenario_names": {k: v["name"] for k, v in t["scenarios"].items()},
                       "shocks": {k: v.get("shocks", {}) for k, v in t["scenarios"].items()},
                       "rows": rows, "comparison": doc["model_comparison"]})
    write("markets.json", {"groups": groups, "series": entries, "impact": impact,
                           "notes": {"derived_only": "Yahoo-sourced series (equity indices, gold) are shown only as "
                                                     "changes and indexed paths (start = 100), never as levels.",
                                     "units": "Changes: % for prices, indices and FX; bp (basis points, 1/100 of a "
                                              "percentage point) for yields; pp (percentage points) for inflation."}})


def build_forecasts(update: bool, today: date) -> tuple[list[dict], dict]:
    status = {"created": [], "updated": [], "unchanged": [], "errors": [], "resolved": []}
    if update:
        status.update(forecasting.update_registry(today))
        status["resolved"] = [r["forecast_id"] for r in forecasting.resolve_due(today)]
    snaps = registry.snapshots()
    res = {r["forecast_id"]: r for r in registry.resolutions()}
    history: dict[str, list[dict]] = {}
    for r in snaps:
        history.setdefault(r["forecast_id"], []).append(
            {"snapshot": r["snapshot"], "created_at": r["created_at"], "probability": r["probability"],
             "hash": r["hash"]})
    latest = []
    for fid, r in registry.latest_by_id(snaps).items():
        first = history[fid][0]
        item = {**r, "history": history[fid], "first_probability": first["probability"],
                "first_created_at": first["created_at"], "resolution": res.get(fid),
                "status": ("annulled" if res[fid]["outcome"] == "annulled" else "resolved") if fid in res else (
                    "closed" if today > date.fromisoformat(r["forecast_close"]) else "open")}
        latest.append(item)
        write(f"forecasts/{fid}.json", item)
    latest.sort(key=lambda f: (f["status"] != "open", f["resolution_deadline"]))
    qualitative = [{**q, "theme": t["slug"], "theme_title": t["title"], "tier": "D"}
                   for t in research.themes() for q in t.get("qualitative_outlook", [])]
    write("forecasts/index.json", {"forecasts": latest, "qualitative": qualitative,
                                   "tiers": {"A": "Model: reproducible statistical model, backtested",
                                             "B": "Reference class or statistical baseline",
                                             "C": "Market-implied comparator (not ours)",
                                             "D": "Qualitative: no defensible number"},
                                   "update_rule": "A new snapshot is appended only when a question is new or its "
                                                  "probability moves by at least 1 percentage point, and never "
                                                  "after the question closes."})
    integrity = registry.verify(snaps) + registry.verify(registry.resolutions())
    score = forecasting.score_forecasts(snaps, registry.resolutions())
    write("tracker.json", {"score": score, "n_forecasts": len(latest),
                           "n_open": sum(1 for f in latest if f["status"] == "open"),
                           "n_resolved": len(res), "integrity_errors": integrity,
                           "registry_url": "https://github.com/JakubKopczynskii/france-political-intelligence/blob/main/forecasts/registry.jsonl",
                           "snapshots": snaps, "resolutions": list(res.values())})
    return latest, status


def build_sources(intel: dict) -> None:
    with open(RESEARCH_DIR / "sources" / "data_sources.yaml", encoding="utf-8") as f:
        register = yaml.safe_load(f)["sources"]
    write("sources.json", {"register": register, "feeds": intel["feeds"],
                           "fetch_log": fetch.fetch_log_summary(),
                           "bibliography": list(research.bibliography().values()),
                           "series": [{"id": s.id, "label": s.label, "provider": s.provider, "source_id": s.source_id,
                                       "frequency": s.frequency, "redistribution": s.redistribution}
                                      for s in S.SERIES.values()]})


# ------------------------------------------------------------------ France module (existing API)

PUBLISHER_TEXT_KEYS = ("content_snippet", "content", "summary_text")


def strip_publisher_text(obj):
    """Public snapshots carry headlines and links only: article snippets from publishers are not redistributed."""
    if isinstance(obj, dict):
        return {k: ("" if k in PUBLISHER_TEXT_KEYS and isinstance(v, str) else strip_publisher_text(v))
                for k, v in obj.items()}
    if isinstance(obj, list):
        return [strip_publisher_text(v) for v in obj]
    return obj


def build_france(run_jobs: bool) -> dict:
    """Snapshot the existing FastAPI GET endpoints so the France pages work on the static site."""
    import os
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from fastapi.testclient import TestClient
    from database import SessionLocal, engine
    import main
    from models import Company, Portfolio, PoliticalScenario
    from seed_data import create_tables, seed_demo_data
    from services import jobs

    os.makedirs(Path(__file__).resolve().parent.parent.parent / "data", exist_ok=True)
    create_tables(engine)
    main._migrate_db(engine)
    with SessionLocal() as db:
        if db.query(PoliticalScenario).count() == 0:
            seed_demo_data(db)
        jobs.restore_priors(db)
        jobs.retire_dead_feeds(db)
        jobs.sync_feeds(db)
        jobs.retag_articles(db)
        jobs.sync_companies(db)
    if run_jobs:
        try:
            asyncio.run(jobs.run_due_jobs())
        except Exception as exc:
            print(f"[publish] France jobs failed: {exc}")

    client = TestClient(main.app)   # no `with`: does not start the background scheduler
    with SessionLocal() as db:
        scenario_ids = [s.id for s in db.query(PoliticalScenario).all()]
        tickers = [c.ticker for c in db.query(Company).all()]
        # PRIVACY: only the built-in demo portfolio is ever published. Imported portfolios stay local.
        demo = db.query(Portfolio).filter(Portfolio.is_demo == True).first()  # noqa: E712
    paths = ["/api/health", "/api/news?limit=200", "/api/events", "/api/scenarios", "/api/companies",
             "/api/portfolio/demo", "/api/ecb", "/api/methodology", "/api/analysis/cac40-matrix",
             "/api/analysis/sentiment", "/api/analysis/episodes", "/api/election/presidential",
             "/api/election/calendar", "/api/election/market-risk", "/api/election/history"]
    paths += [f"/api/scenarios/{i}" for i in scenario_ids] + [f"/api/companies/{t}" for t in tickers]
    if demo:
        paths += [f"/api/portfolio/{demo.id}", f"/api/portfolio/{demo.id}/election-exposure"]
    ok, failed = 0, []
    for p in paths:
        try:
            r = client.get(p)
            if r.status_code != 200:
                failed.append(f"{p}: HTTP {r.status_code}")
                continue
            rel = p.split("?")[0].lstrip("/")
            write(f"{rel}.json", strip_publisher_text(r.json()))
            ok += 1
        except Exception as exc:
            failed.append(f"{p}: {type(exc).__name__}: {str(exc)[:120]}")
    return {"endpoints_published": ok, "failed": failed, "demo_portfolio_id": demo.id if demo else None}


# ------------------------------------------------------------------ main

def run(update_forecasts: bool = True, use_gdelt: bool = True, france: bool = True, run_jobs: bool = True,
        clean: bool = False) -> dict:
    today = date.today()
    started = datetime.now(timezone.utc)
    if clean and PUBLIC_DATA_DIR.exists():
        shutil.rmtree(PUBLIC_DATA_DIR)
    problems = research.validate()
    if problems:
        raise SystemExit("Research validation failed:\n" + "\n".join(problems))
    steps = {}

    def step(name, fn, *a, **k):
        try:
            steps[name] = {"ok": True}
            return fn(*a, **k)
        except Exception as exc:
            steps[name] = {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:300]}"}
            traceback.print_exc()
            return None

    forecasts_latest, fstatus = step("forecasts", build_forecasts, update_forecasts, today) or ([], {})
    intel = step("intelligence", news.run, research.themes(), use_gdelt=use_gdelt) or {"stories": [], "feeds": []}
    step("story_analysis", analyse_official, intel)
    coverage_info = step("coverage", build_coverage, intel) or {}   # needs the publishers' snippets, so before they are dropped
    for s in intel["stories"]:
        s.pop("snippet", None)
    write("intelligence.json", intel)
    matches = step("themes", build_themes, intel, forecasts_latest) or {}
    step("history", build_history, matches)
    step("markets", build_markets)
    france_status = step("france", build_france, run_jobs) if france else {"skipped": True}
    step("sources", build_sources, intel)
    manifest = {"generated_at": started.isoformat(timespec="seconds"),
                "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "engine_commit": forecasting.git_commit(), "steps": steps, "forecast_update": fstatus,
                "france": france_status, "disclaimer": DISCLAIMER,
                "counts": {"stories": len(intel.get("stories", [])), "themes": len(research.themes()),
                           "cases": len(research.cases()), "forecasts": len(forecasts_latest),
                           "series": len(S.SERIES), "coverage": coverage_info},
                "stale_after_hours": 36}
    write("manifest.json", manifest)
    return manifest


def main_cli():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-forecast-update", action="store_true", help="publish without appending to the registry")
    ap.add_argument("--no-gdelt", action="store_true")
    ap.add_argument("--no-france", action="store_true", help="skip the France module snapshot")
    ap.add_argument("--no-jobs", action="store_true", help="do not run the France data jobs before snapshotting")
    ap.add_argument("--offline", action="store_true", help="use cached downloads only (no network)")
    args = ap.parse_args()
    if args.offline:
        fetch.OFFLINE = True
    m = run(update_forecasts=not args.no_forecast_update, use_gdelt=not args.no_gdelt and not args.offline,
            france=not args.no_france, run_jobs=not args.no_jobs and not args.offline)
    print(json.dumps({k: m[k] for k in ("generated_at", "steps", "counts", "forecast_update")}, indent=1))
    failed = [k for k, v in m["steps"].items() if not v["ok"]]
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main_cli()
