"""
Today's Intelligence pipeline (deterministic; no AI key needed).

ingest  -> official RSS/Atom feeds (research/sources/feeds.yaml) + optional GDELT discovery
normalise -> https-only URLs, stripped text, UTC timestamps
classify  -> category (12 economic categories) and regions, from keyword dictionaries
cluster   -> same underlying event = similar titles within 72h (token-shingle Jaccard)
score     -> documented significance formula (see SIGNIFICANCE_DOC)
link      -> Themes, via declarative rules in research/themes/*.yaml
"""
from __future__ import annotations

import calendar
import hashlib
import json
import math
import time
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta, timezone
from html import unescape
from urllib.parse import quote, urlparse

import yaml

from meridian import fetch
from meridian.paths import RESEARCH_DIR

# ------------------------------------------------------------------ taxonomy

CATEGORIES: dict[str, dict] = {
    "monetary_policy": {"label": "Central banks & rates", "weight": 1.0, "keywords": [
        "monetary policy", "interest rate", "bank rate", "policy rate", "rate decision", "rate cut", "rate hike",
        "raises rates", "cuts rates", "fomc", "federal open market committee", "governing council",
        "monetary policy committee", "mpc ", "basis points", "quantitative tightening", "quantitative easing",
        "balance sheet reduction", "deposit facility", "federal funds", "forward guidance"]},
    "inflation": {"label": "Inflation & prices", "weight": 0.9, "keywords": [
        "inflation", "consumer prices", "cpi", "hicp", "price index", "deflation", "disinflation", "cost of living"]},
    "fiscal_debt": {"label": "Government debt & fiscal policy", "weight": 0.9, "keywords": [
        "budget", "fiscal", "deficit", "public debt", "government debt", "borrowing", "gilt", "treasury bond",
        "debt ceiling", "spending review", "autumn statement", "spring statement", "tax ", "taxes", "taxation",
        "bond auction", "sovereign debt", "debt management"]},
    "growth": {"label": "Growth & recession", "weight": 0.8, "keywords": [
        "gdp", "economic growth", "recession", "contraction", "output", "productivity", "economic outlook",
        "growth forecast", "slowdown", "stagnation"]},
    "labour": {"label": "Jobs & wages", "weight": 0.7, "keywords": [
        "unemployment", "employment", "jobs", "payrolls", "wages", "labour market", "labor market", "earnings"]},
    "banking_stability": {"label": "Banking & financial stability", "weight": 0.85, "keywords": [
        "financial stability", "bank failure", "systemic risk", "stress test", "capital requirements", "liquidity",
        "bank resolution", "deposit insurance", "prudential", "basel", "non-bank", "leverage", "systemic"]},
    "geopolitics": {"label": "Geopolitics & conflict", "weight": 0.85, "keywords": [
        "war", "conflict", "military", "invasion", "ceasefire", "missile", "attack", "sanction", "sanctions",
        "designat", "terrorist", "nuclear", "defence", "defense"]},
    "trade": {"label": "Trade, tariffs & supply chains", "weight": 0.8, "keywords": [
        "tariff", "trade deal", "trade agreement", "trade war", "export controls", "exports", "imports",
        "customs", "supply chain", "trade policy", "world trade organization", "wto", "free trade"]},
    "energy_commodities": {"label": "Energy & commodities", "weight": 0.8, "keywords": [
        "oil", "crude", "brent", "natural gas", "lng", "opec", "energy prices", "electricity", "commodit",
        "gold", "copper", "wheat"]},
    "currency_sovereign": {"label": "Currencies & sovereign risk", "weight": 0.75, "keywords": [
        "exchange rate", "currency", "sterling", "dollar", "euro ", "yen", "yuan", "renminbi", "devaluation",
        "credit rating", "downgrade", "default", "capital flight", "reserves"]},
    "technology": {"label": "Technology & productivity", "weight": 0.5, "keywords": [
        "artificial intelligence", " ai ", "semiconductor", "chips", "digital euro", "stablecoin", "crypto",
        "fintech", "cyber", "tokenis", "tokeniz", "payment system"]},
    "corporate": {"label": "Corporate & markets", "weight": 0.4, "keywords": [
        "merger", "acquisition", "earnings", "ipo", "listing", "shareholder", "stock market", "equities"]},
}
UNCLASSIFIED_WEIGHT = 0.15

REGIONS: dict[str, dict] = {
    "UK": {"label": "United Kingdom", "keywords": ["united kingdom", " uk ", "u.k.", "britain", "british", "england",
                                                   "scotland", "wales", "bank of england", "sterling", "gilt",
                                                   "hm treasury", "chancellor of the exchequer", "london"]},
    "EU": {"label": "Euro area & EU", "keywords": ["euro area", "eurozone", "euro zone", "ecb", "european union",
                                                   " eu ", "european commission", "france", "french", "germany",
                                                   "german", "italy", "italian", "spain", "spanish", "brussels",
                                                   "lagarde", "eurostat", "bundesbank"]},
    "US": {"label": "United States", "keywords": ["united states", " u.s.", " us ", "american", "federal reserve",
                                                  "fomc", "washington", "white house", "congress", "wall street"]},
    "CN": {"label": "China", "keywords": ["china", "chinese", "beijing", "yuan", "renminbi", "pboc",
                                          "people's bank of china", "hong kong", "shanghai", "xi jinping"]},
    "JP": {"label": "Japan", "keywords": ["japan", "japanese", "bank of japan", "boj", "tokyo", " yen"]},
    "IN": {"label": "India", "keywords": ["india", "indian", "reserve bank of india", "rupee", "new delhi"]},
    "ME": {"label": "Middle East", "keywords": ["iran", "israel", "saudi", "gulf", "middle east", "yemen", "houthi",
                                                "iraq", "syria", "qatar", "uae", "emirates", "gaza", "lebanon",
                                                "red sea", "strait of hormuz"]},
    "RU": {"label": "Russia & Ukraine", "keywords": ["russia", "russian", "ukraine", "ukrainian", "kremlin",
                                                     "moscow", "kyiv"]},
    "LATAM": {"label": "Latin America", "keywords": ["brazil", "mexico", "argentina", "chile", "colombia",
                                                     "venezuela", "peru", "latin america"]},
    "AF": {"label": "Africa", "keywords": ["africa", "nigeria", "south africa", "egypt", "kenya", "ethiopia"]},
}
CORE_REGIONS = ["UK", "EU", "US", "CN"]

SOURCE_TIER_WEIGHT = {"official": 1.0, "publisher": 0.85}

# Scheduled, market-moving releases get a boost; routine administrative notices a penalty.
KEY_EVENT_PATTERNS = [
    "fomc statement", "monetary policy decision", "monetary policy decisions", "bank rate", "monetary policy report",
    "monetary policy summary", "economic projections", "financial stability report", "budget", "fiscal event",
    "interest rate decision", "rate decision", "spending review", "gdp first estimate", "consumer price inflation",
    "tariffs on", "new tariffs", "tariff increase", "sanctions on", "new export controls",
]
ROUTINE_PATTERNS = [
    "enforcement action", "civil monetary penalty", "appoints", "appointed", "statutory guidance", "guidance:",
    "consultation", "factsheet", "a guide", "mutual ownership", "termination of", "approval of application",
    "vacancy", "job advert", "foi release", "corporate report", "transparency data", "official statistics:",
    "minutes of the", "speech", "reference documents", "duty suspensions", "appealing a", "penalties for",
]

SIGNIFICANCE_DOC = (
    "significance = 100 × category_weight × source_weight × breadth × recency × theme_bonus × event_adjustment, "
    "capped at 100. "
    "category_weight: 0.4–1.0 by economic category (0.15 if unclassified). source_weight: official 1.0, "
    "publisher 0.85. breadth = 1 + 0.35·ln(number of independent publishers). recency = exp(−age_days / 5). "
    "theme_bonus = 1.25 when the story is linked to a tracked Theme. event_adjustment = 1.5 for scheduled "
    "market-moving releases (rate decisions, budgets, CPI, tariffs, sanctions packages), 0.4 for routine notices "
    "(appointments, guidance, enforcement actions, speeches); otherwise 1."
)

# ------------------------------------------------------------------ helpers

_TAG_RE = re.compile(r"<[^>]+>")


def clean_text(s: str | None, limit: int = 600) -> str:
    s = unescape(_TAG_RE.sub(" ", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit].rstrip() + ("…" if len(s) > limit else "")


def safe_url(url: str | None) -> str | None:
    """Only absolute https URLs are ever rendered as links."""
    if not url:
        return None
    url = url.strip()
    p = urlparse(url)
    return url if p.scheme == "https" and p.netloc else None


def _padded(text: str) -> str:
    return f" {text.lower()} "


def classify_categories(text: str) -> list[str]:
    t = _padded(text)
    hits = []
    for cat, cfg in CATEGORIES.items():
        n = sum(1 for kw in cfg["keywords"] if kw in t)
        if n:
            hits.append((n * cfg["weight"], cat))
    return [c for _, c in sorted(hits, reverse=True)]


def classify_regions(text: str, default: list[str] | None = None) -> list[str]:
    t = _padded(re.sub(r"[^\w\s.'-]", " ", text))
    found = [code for code, cfg in REGIONS.items() if any(kw in t for kw in cfg["keywords"])]
    return found or list(default or [])


_STOP = set("the a an of to in on for and or with by at from as is are be its it this that new says said will "
            "over after into than more about amid against de la le les des du et".split())


def title_tokens(title: str) -> set[str]:
    words = [w for w in re.findall(r"[a-z0-9]+", title.lower()) if w not in _STOP and len(w) > 2]
    return set(words)


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


# ------------------------------------------------------------------ model

@dataclass
class Story:
    id: str
    title: str
    url: str
    publisher: str
    source_id: str
    source_kind: str              # "official" | "publisher"
    published_at: str             # ISO UTC
    summary: str | None           # only where redistribution allows
    regions: list[str]
    categories: list[str]
    information_type: str         # "official_release" | "reported"
    also_reported_by: list[dict] = field(default_factory=list)
    themes: list[str] = field(default_factory=list)
    snippet: str = ""             # publisher's own text: used for local analysis, never published
    significance: float = 0.0
    significance_parts: dict = field(default_factory=dict)

    @property
    def text(self) -> str:
        return f"{self.title} {self.summary or ''}"


def _story_id(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()[:12]


def _load_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_feeds() -> list[dict]:
    return _load_yaml(RESEARCH_DIR / "sources" / "feeds.yaml")["feeds"]


def load_redistribution() -> dict[str, str]:
    reg = _load_yaml(RESEARCH_DIR / "sources" / "data_sources.yaml")["sources"]
    return {s["id"]: s["redistribution"] for s in reg}


def _entry_time(entry) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        if entry.get(key):
            return datetime.fromtimestamp(calendar.timegm(entry[key]), tz=timezone.utc)
    return None


PUBLISHER_MAX_AGE_DAYS = 3
PUBLISHER_MAX_ITEMS = 12


def parse_feed(raw: bytes, feed: dict, redistribution: dict[str, str]) -> list[Story]:
    import feedparser
    parsed = feedparser.parse(raw)
    out = []
    allow_summary = redistribution.get(feed["source_id"]) == "full"
    for e in parsed.entries:
        url = safe_url(e.get("link"))
        title = clean_text(e.get("title"), 300)
        ts = _entry_time(e)
        if not url or not title or ts is None:
            continue
        summary = clean_text(e.get("summary") or "", 400) if allow_summary else None
        text = f"{title} {summary or ''}"
        kind = feed.get("kind", "official")
        if kind == "publisher":
            if ts < datetime.now(timezone.utc) - timedelta(days=PUBLISHER_MAX_AGE_DAYS):
                continue
            # Publishers cover everything; keep only items with an economic category.
            if not classify_categories(f"{title} {clean_text(e.get('summary'), 400)}"):
                continue
        out.append(Story(
            id=_story_id(url), title=title, url=url, publisher=feed["publisher"], source_id=feed["source_id"],
            source_kind=feed.get("kind", "official"), published_at=ts.isoformat(), summary=summary or None,
            regions=classify_regions(text, feed.get("regions")), categories=classify_categories(text),
            information_type="official_release" if kind == "official" else "reported",
            snippet=clean_text(e.get("summary"), 400) if kind == "publisher" else "",
        ))
        if kind == "publisher" and len(out) >= PUBLISHER_MAX_ITEMS:
            break
    return out


# Reuters and AP publish no free RSS feed, so this index is the only way their headlines appear.
GDELT_DOMAINS = ["reuters.com", "apnews.com", "bbc.co.uk", "bbc.com", "ft.com", "cnbc.com", "theguardian.com",
                 "aljazeera.com", "scmp.com", "nikkei.com", "bloomberg.com", "wsj.com", "economist.com",
                 "lemonde.fr", "lesechos.fr", "dw.com", "france24.com", "japantimes.co.jp", "thehindu.com"]
GDELT_QUERY = ('(tariff OR tariffs OR inflation OR "central bank" OR recession OR "bond yields" OR sanctions '
               'OR "oil prices" OR "interest rates" OR "debt crisis")')


GDELT_COMPANY_QUERY = ('(Nvidia OR "Apple Inc" OR iPhone OR "Mercedes-Benz" OR "export controls" OR "chip ban" '
                       'OR "auto tariffs" OR "Chinese electric vehicles")')


def fetch_gdelt(timespan: str = "2d", max_records: int = 75, query: str | None = None) -> list[Story]:
    """Optional discovery of publisher coverage (headline + link only). Fails soft."""
    domains = " OR ".join(f"domain:{d}" for d in GDELT_DOMAINS)
    q = quote(f"{query or GDELT_QUERY} ({domains}) sourcelang:english")
    url = (f"https://api.gdeltproject.org/api/v2/doc/doc?query={q}&mode=artlist&format=json"
           f"&maxrecords={max_records}&timespan={timespan}&sort=hybridrel")
    try:
        raw = fetch.get(url, ttl_hours=3)
    except fetch.FetchError:
        time.sleep(6)  # GDELT allows one request every 5 seconds
        raw = fetch.get(url, ttl_hours=3)
    try:
        arts = json.loads(raw.decode("utf-8", errors="replace")).get("articles", [])
    except json.JSONDecodeError as exc:
        raise fetch.FetchError("GDELT returned a non-JSON response (often a rate limit)") from exc
    out = []
    for a in arts:
        url = safe_url(a.get("url"))
        title = clean_text(a.get("title"), 300)
        try:
            ts = datetime.strptime(a["seendate"], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        except (KeyError, ValueError):
            continue
        if not url or not title:
            continue
        out.append(Story(
            id=_story_id(url), title=title, url=url, publisher=a.get("domain", "unknown"), source_id="gdelt",
            source_kind="publisher", published_at=ts.isoformat(), summary=None,
            regions=classify_regions(title), categories=classify_categories(title), information_type="reported",
        ))
    return out


def cluster(stories: list[Story], threshold: float = 0.45, window_h: float = 72) -> list[Story]:
    """Merge stories about the same event. The earliest official (else earliest) item becomes the lead."""
    ordered = sorted(stories, key=lambda s: (s.source_kind != "official", s.published_at))
    leads: list[tuple[Story, set]] = []
    for s in ordered:
        toks = title_tokens(s.title)
        ts = datetime.fromisoformat(s.published_at)
        for lead, ltoks in leads:
            close = abs((datetime.fromisoformat(lead.published_at) - ts).total_seconds()) <= window_h * 3600
            if close and jaccard(toks, ltoks) >= threshold and lead.url != s.url:
                if s.publisher != lead.publisher and all(r["publisher"] != s.publisher for r in lead.also_reported_by):
                    lead.also_reported_by.append({"publisher": s.publisher, "url": s.url, "title": s.title})
                lead.regions = sorted(set(lead.regions) | set(s.regions))
                break
        else:
            leads.append((s, toks))
    return [l for l, _ in leads]


def link_themes(story: Story, themes: list[dict]) -> list[str]:
    """Declarative rules from each theme's `match` block."""
    t = _padded(story.text)
    linked = []
    for th in themes:
        m = th.get("match", {})
        if m.get("regions") and not set(m["regions"]) & set(story.regions):
            continue
        if any(kw.lower() in t for kw in m.get("keywords_none", [])):
            continue
        cats_ok = not m.get("categories") or bool(set(m["categories"]) & set(story.categories))
        kw_ok = any(kw.lower() in t for kw in m.get("keywords_any", []))
        if cats_ok and kw_ok:
            linked.append(th["slug"])
    return linked


def score(story: Story, now: datetime) -> None:
    cat_w = max((CATEGORIES[c]["weight"] for c in story.categories), default=UNCLASSIFIED_WEIGHT)
    src_w = SOURCE_TIER_WEIGHT.get(story.source_kind, 0.8)
    n_pub = 1 + len(story.also_reported_by)
    breadth = 1 + 0.35 * math.log(n_pub)
    age_d = max(0.0, (now - datetime.fromisoformat(story.published_at)).total_seconds() / 86400)
    recency = math.exp(-age_d / 5)
    theme_bonus = 1.25 if story.themes else 1.0
    t = _padded(story.title)
    event_adj = 1.0
    if any(p in t for p in KEY_EVENT_PATTERNS):
        event_adj = 1.5
    if any(p in t for p in ROUTINE_PATTERNS):
        event_adj = 0.4
    story.significance = round(min(100.0, 100 * cat_w * src_w * breadth * recency * theme_bonus * event_adj), 1)
    story.significance_parts = {"category_weight": cat_w, "source_weight": src_w, "publishers": n_pub,
                                "breadth": round(breadth, 3), "age_days": round(age_d, 2),
                                "recency": round(recency, 3), "theme_bonus": theme_bonus, "event_adjustment": event_adj}


def run(themes: list[dict], now: datetime | None = None, use_gdelt: bool = True,
        max_age_days: int = 14) -> dict:
    now = now or datetime.now(timezone.utc)
    redistribution = load_redistribution()
    stories: list[Story] = []
    feed_status = []
    for feed in load_feeds():
        try:
            raw = fetch.get(feed["url"], ttl_hours=2)
            items = parse_feed(raw, feed, redistribution)
            stories += items
            feed_status.append({"id": feed["id"], "publisher": feed["publisher"], "ok": True, "items": len(items)})
        except Exception as exc:
            feed_status.append({"id": feed["id"], "publisher": feed["publisher"], "ok": False,
                                "error": f"{type(exc).__name__}: {str(exc)[:160]}"})
    if use_gdelt:
        for gid, label, q in (("gdelt", "GDELT discovery (optional)", None),
                              ("gdelt-companies", "GDELT discovery, company topics (optional)", GDELT_COMPANY_QUERY)):
            try:
                items = fetch_gdelt(query=q)
                stories += items
                feed_status.append({"id": gid, "publisher": label, "ok": True, "items": len(items)})
            except Exception as exc:
                feed_status.append({"id": gid, "publisher": label, "ok": False,
                                    "error": f"{type(exc).__name__}: {str(exc)[:160]}"})
            time.sleep(6)   # GDELT allows one request every 5 seconds

    cutoff = now - timedelta(days=max_age_days)
    stories = [s for s in stories if datetime.fromisoformat(s.published_at) >= cutoff]
    # exact-URL dedup, then event clustering
    stories = list({s.url: s for s in stories}.values())
    stories = cluster(stories)
    for s in stories:
        s.themes = link_themes(s, themes)
        score(s, now)
    stories.sort(key=lambda s: s.significance, reverse=True)
    return {
        "generated_at": now.isoformat(),
        "stories": [asdict(s) for s in stories],
        "feeds": feed_status,
        "method": {"significance": SIGNIFICANCE_DOC,
                   "clustering": "Titles reduced to content words; items with Jaccard similarity ≥ 0.45 published "
                                 "within 72 hours are treated as one event.",
                   "classification": "Keyword dictionaries for 12 economic categories and 10 regions "
                                     "(meridian/news.py). Deterministic; no AI used.",
                   "summaries": "Short extracts are shown only for official sources whose terms allow reuse; "
                                "all other items are headline + link."},
        "categories": {k: v["label"] for k, v in CATEGORIES.items()},
        "regions": {k: v["label"] for k, v in REGIONS.items()},
    }
