"""
Background data jobs. Each job is guarded so it runs at most once per day
(historical episodes: once per week). `scheduler_loop` re-checks every 6 hours,
so data refreshes daily without restarting the backend.
"""
from __future__ import annotations
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from database import SessionLocal
from services import cache_guard
from services.store import get_cache, set_cache, save_snapshot

log = logging.getLogger("jobs")
CHECK_INTERVAL_SECONDS = 6 * 3600


def sync_companies(db) -> int:
    """Align the companies table with cac40.py (fixes tickers seeded by older versions)."""
    from cac40 import CAC40
    from models import Company
    by_name = {c.name: c for c in db.query(Company).all()}
    changed = 0
    for entry in CAC40:
        row = by_name.get(entry["name"])
        if row is None:
            row = Company(ticker=entry["ticker"], name=entry["name"], sector=entry["sector"],
                          listing_currency="EUR", index_member="CAC40", is_synthetic_exposure=True)
            db.add(row)
        fields = {
            "ticker": entry["ticker"], "isin": entry["isin"], "sector": entry["sector"], "subsector": entry["subsector"],
            "french_revenue_pct": entry["french_pct"], "european_revenue_pct": entry["euro_pct"],
            "global_revenue_pct": entry["global_pct"], "revenue_source": "Approximate split from 2023 annual reports",
        }
        if any(getattr(row, k) != v for k, v in fields.items()):
            for k, v in fields.items():
                setattr(row, k, v)
            changed += 1
    db.commit()
    return changed


# Feeds that no longer exist upstream. Disabled on start-up so older databases stop polling them.
# Discontinued, or refusing automated readers (HTTP 403).
DEAD_FEEDS = {"https://feeds.reuters.com/reuters/businessNews", "https://www.lesechos.fr/rss/rss_une.xml",
              "https://services.lesechos.fr/rss/les-echos-economie.xml", "https://www.gouvernement.fr/flux-rss"}


def retire_dead_feeds(db) -> int:
    from models import Feed
    rows = db.query(Feed).filter(Feed.feed_url.in_(DEAD_FEEDS), Feed.health_status != "disabled").all()
    for row in rows:
        row.health_status = "disabled"
    db.commit()
    return len(rows)


# (source name, language, feed url)
EXTRA_FEEDS = [
    ("Franceinfo", "fr", "https://www.francetvinfo.fr/economie.rss"),
    ("Franceinfo", "fr", "https://www.francetvinfo.fr/politique.rss"),
    ("Le Figaro", "fr", "https://www.lefigaro.fr/rss/figaro_economie.xml"),
    ("Le Figaro", "fr", "https://www.lefigaro.fr/rss/figaro_politique.xml"),
    ("RFI", "fr", "https://www.rfi.fr/fr/%C3%A9conomie/rss"),
    ("France 24", "en", "https://www.france24.com/en/france/rss"),
    ("Politico Europe", "en", "https://www.politico.eu/feed/"),
]


def sync_feeds(db) -> int:
    """Add the extra press feeds to an existing database (idempotent)."""
    from models import Feed, Source
    added = 0
    for name, language, url in EXTRA_FEEDS:
        if db.query(Feed).filter(Feed.feed_url == url).first():
            continue
        source = db.query(Source).filter(Source.name == name).first()
        if source is None:
            source = Source(name=name, url="https://" + url.split("/")[2], source_type="news",
                            quality_tier=1, language=language)
            db.add(source)
            db.flush()
        db.add(Feed(source_id=source.id, feed_url=url, health_status="unchecked"))
        added += 1
    db.commit()
    return added


def retag_articles(db) -> int:
    """Re-apply the current tagging rules to stored articles (idempotent)."""
    import json
    from models import Article
    from services.rss_ingestion import apply_topic_tags, is_off_topic, rank_score
    changed = 0
    for a in db.query(Article).filter(Article.is_synthetic == False).all():  # noqa: E712
        tags = [] if is_off_topic(a.url, a.title) else apply_topic_tags(a.title or "", a.content_snippet or "")
        score = rank_score(a.title or "", tags)
        if json.dumps(tags) != a.topic_tags or score != a.relevance_score:
            a.topic_tags, a.relevance_score = json.dumps(tags), score
            changed += 1
    db.commit()
    return changed


def restore_priors(db) -> None:
    """Fill prior_probability for scenarios created before the column existed."""
    from models import PoliticalScenario
    from seed_data import SCENARIO_PRIORS
    for row in db.query(PoliticalScenario).filter(PoliticalScenario.prior_probability == None).all():  # noqa: E711
        row.prior_probability = SCENARIO_PRIORS.get(row.name, row.probability)
    db.commit()


async def run_presidential_update() -> dict:
    from services import presidential
    pres = await asyncio.to_thread(presidential.run)
    with SessionLocal() as db:
        set_cache(db, "presidential", pres)
        save_snapshot(db, "presidential", {
            "p_win": {c["name"]: c["p_win"] for c in pres["candidates"] if c["p_win"] >= 0.001},
            "blocs": pres["blocs"],
        })
        cache_guard.record_fetch(db, "presidential_polls", pres["window"]["n_polls"])
    top = pres["candidates"][0]
    print(f"[jobs] Presidential polls: {pres['window']['n_polls']} recent polls, favourite {top['name']} {top['p_win']:.0%}")
    return pres


async def run_ai_extraction() -> None:
    from services.groq_extractor import groq_available, run_extraction
    if not groq_available():
        print("[jobs] AI extraction skipped — set OLLAMA_MODEL or GROQ_API_KEY in .env")
        return
    with SessionLocal() as db:
        result = await run_extraction(db, limit=30)
        # If every article failed, record an error so the next run today retries.
        failed = result["processed"] and not result["saved"]
        cache_guard.record_fetch(db, "ai_extraction", result["saved"], "error" if failed else "ok")
    print(f"[jobs] AI extraction: saved {result['saved']}/{result['processed']} articles")


async def run_story_analysis() -> None:
    from services import story_analysis
    from services.groq_extractor import groq_available
    if not groq_available():
        return
    with SessionLocal() as db:
        result = await story_analysis.run(db, limit=40)
        failed = result["processed"] and not result["saved"]
        cache_guard.record_fetch(db, "story_analysis", result["saved"], "error" if failed else "ok")
    print(f"[jobs] Story analysis: saved {result['saved']}/{result['processed']} articles")


async def run_signal_blend() -> None:
    from services.probability_engine import compute_probabilities
    with SessionLocal() as db:
        result = await compute_probabilities(db, persist=True)
        cache_guard.record_fetch(db, "signal_blend", len(result["sources_active"]))
    probs = {k: f"{v:.1%}" for k, v in result["probabilities"].items()}
    print(f"[jobs] Signal blend — sources: {result['sources_active']}, probs: {probs}")


async def run_historical(force: bool = False) -> None:
    from services import historical
    with SessionLocal() as db:
        cached = get_cache(db, "historical_episodes", max_age_hours=None if force else 24 * 7)
        if cached and not force:
            return
    data = await historical.compute()
    with SessionLocal() as db:
        set_cache(db, "historical_episodes", data)
    print(f"[jobs] Historical episodes computed: {len(data['episodes'])}")


async def run_market_risk() -> None:
    from services import market_risk
    data = await market_risk.compute()
    with SessionLocal() as db:
        set_cache(db, "market_risk", data)
        cache_guard.record_fetch(db, "market_risk", len(data["components"]))
    print(f"[jobs] Market risk gauge: {data['composite']['score']} ({data['composite']['label']})")


async def run_price_fetch() -> None:
    from services import price_fetcher
    with SessionLocal() as db:
        count = await price_fetcher.refresh_prices(db)
        cache_guard.record_fetch(db, "market_prices", count)
    print(f"[jobs] Price fetch: {count} tickers cached")


async def run_covariance_fetch() -> None:
    from models import Company
    from services.covariance_fetcher import refresh_covariance
    with SessionLocal() as db:
        tickers = [c.ticker for c in db.query(Company).all()]
        data = await refresh_covariance(db, tickers)
    print(f"[jobs] Covariance: {len(data.get('tickers', []))} tickers, {data.get('n_days')} trading days")


async def run_polymarket() -> None:
    from services import probability_fetcher
    with SessionLocal() as db:
        count = await probability_fetcher.refresh_scenario_probabilities(db)
        cache_guard.record_fetch(db, "polymarket_probs", count, "ok" if count else "partial")


async def run_rss_ingestion() -> None:
    """Fetch every enabled RSS feed (previously only on POST /api/news/refresh)."""
    from models import Feed
    from routers.news import _refresh_single_feed
    with SessionLocal() as db:
        feed_ids = [f.id for f in db.query(Feed).filter(Feed.health_status != "disabled").all()]
    for feed_id in feed_ids:
        await _refresh_single_feed(feed_id)
    with SessionLocal() as db:
        ok = db.query(Feed).filter(Feed.id.in_(feed_ids), Feed.health_status == "ok").count()
        cache_guard.record_fetch(db, "rss_feeds", ok, "ok" if ok == len(feed_ids) else "partial")
    print(f"[jobs] RSS: {ok}/{len(feed_ids)} feeds fetched")


async def _guarded(fetch_type: str, job, *args) -> None:
    with SessionLocal() as db:
        if not cache_guard.should_fetch(db, fetch_type):
            return
    try:
        await job(*args)
    except Exception as e:
        with SessionLocal() as db:
            cache_guard.record_fetch(db, fetch_type, 0, "error", str(e)[:500])
        print(f"[jobs] {fetch_type} failed: {e}")


async def _political_pipeline() -> None:
    # Order matters: the blend reads the poll simulation and stored AI extractions,
    # and AI extraction reads freshly ingested articles.
    await _guarded("rss_feeds", run_rss_ingestion)
    await _guarded("presidential_polls", run_presidential_update)
    await _guarded("ai_extraction", run_ai_extraction)
    await _guarded("signal_blend", run_signal_blend)
    await _guarded("story_analysis", run_story_analysis)


async def run_due_jobs() -> None:
    await asyncio.gather(
        _guarded("market_prices", run_price_fetch),
        _guarded("covariance", run_covariance_fetch),
        _guarded("polymarket_probs", run_polymarket),
        _guarded("market_risk", run_market_risk),
        _guarded("historical_episodes", run_historical),
        _political_pipeline(),
    )


async def scheduler_loop() -> None:
    while True:
        try:
            await run_due_jobs()
        except Exception as e:
            print(f"[jobs] scheduler error: {e}")
        await asyncio.sleep(CHECK_INTERVAL_SECONDS)
