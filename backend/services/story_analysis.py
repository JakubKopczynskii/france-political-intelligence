"""
Story analysis: for one news item, which themes it belongs to, which CAC 40
stocks are exposed, and which historical cases share its economic mechanisms.

The model only picks from closed lists (mechanisms, themes, sectors) and writes a
short summary. History matching and company lists are computed here, so the model
cannot invent a case or a ticker. An empty answer is a valid answer.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from functools import lru_cache

import yaml

from cac40 import CAC40
from meridian import research
from meridian.paths import RESEARCH_DIR
from services import groq_extractor as ai

log = logging.getLogger(__name__)

VERSION = "story-3"
STORED_PROVIDERS = ("ollama-story", "groq-story")
DIRECTIONS = ("positive", "negative", "unclear")
# Shorter or alternative names that headlines use.
ALIASES = {
    "Airbus": ["Airbus"], "LVMH": ["LVMH", "Louis Vuitton"], "Société Générale": ["Société Générale", "SocGen"],
    "BNP Paribas": ["BNP Paribas", "BNP"], "Compagnie de Saint-Gobain": ["Saint-Gobain"],
    "Hermès International": ["Hermès"], "Publicis Groupe": ["Publicis"], "Schneider Electric": ["Schneider Electric"],
}
SECTORS = sorted({c["sector"] for c in CAC40})


def _prompt() -> str:
    mech = research.mechanisms()["items"]
    lines = "\n".join(f"- {k}: {v.get('label') or v.get('name')}. {' '.join(str(v.get('description', '')).split())}"
                      for k, v in mech.items())
    themes = "\n".join(f"- {t['slug']} (only for {', '.join(t['regions'])}): {t['title']}" for t in research.themes())
    return f"""You analyse one news item for investors. Return ONLY JSON:
{{"economic": true|false,
 "summary": "2 short plain-English sentences saying what happened",
 "why_it_matters": "1 sentence on the economic or market relevance",
 "mechanisms": [],
 "themes": [],
 "new_theme": "",
 "sectors": [{{"sector": "", "direction": "positive|negative|unclear", "reason": "max 15 words"}}]}}

If the item is not about the economy, markets, government policy, elections, war, trade or energy (sport,
culture, lifestyle, obituaries, accidents), set economic=false and leave every list and new_theme empty.
Only add something the text clearly supports. Fewer is better. Do not guess.

mechanisms: at most 2 ids from this list. Include one only if the text reports that it is happening now or is
an explicit, serious threat. A routine meeting, speech, rule change, consultation or budget announcement has
no mechanism: use []. An ordinary budget deficit is not fiscal_dominance or money_supply_expansion. A new
banking regulation is not a banking_panic. A scheduled interest-rate decision that changes nothing unusual is
not a monetary_tightening_shock. Most stories have none.
{lines}

themes: at most 2 ids from this list. Use a theme only if the story is about that country or region
(French or euro-area public finances belong to euro-spreads-france, not to the UK or US themes):
{themes}

new_theme: if the story belongs to a bigger lasting economic or political story that is NOT in the list above,
name it in 2 to 5 English words (for example "French presidential race"), otherwise "".

Direction is the likely effect on that sector's share prices: for example a supply disruption that raises
the oil price is positive for Energy and negative for Industrials. Use "unclear" when in doubt.

The summary must only restate the text: add no facts, reactions or consequences that it does not say.

sectors: at most 3, spelled exactly as one of: {", ".join(SECTORS)}."""


def _ask(title: str, snippet: str) -> dict:
    messages = [{"role": "system", "content": _prompt()},
                {"role": "user", "content": f"TITLE: {title}\n\nTEXT: {(snippet or '')[:900]}"}]
    if ai.PROVIDER == "ollama":
        return ai._chat_local(messages)
    reply = ai._get_client().chat.completions.create(
        model=ai._MODEL, messages=messages, max_tokens=1500, temperature=0.1,
        response_format={"type": "json_object"})
    return json.loads(reply.choices[0].message.content or "{}")


def _list(value) -> list:
    return value if isinstance(value, list) else []


def validate(raw: dict) -> dict:
    """Keep only values from the closed lists."""
    economic = raw.get("economic") is True
    known_mech = research.mechanisms()["items"]
    known_themes = {t["slug"] for t in research.themes()}
    sectors, seen = [], set()
    for s in _list(raw.get("sectors")):
        if isinstance(s, dict) and s.get("sector") in SECTORS and s["sector"] not in seen:
            seen.add(s["sector"])
            direction = s.get("direction") if s.get("direction") in DIRECTIONS else "unclear"
            sectors.append({"sector": s["sector"], "direction": direction, "reason": str(s.get("reason") or "")[:140]})
    new_theme = str(raw.get("new_theme") or "").strip()[:60]
    return {
        "economic": economic,
        "summary": str(raw.get("summary") or "")[:500],
        "why_it_matters": str(raw.get("why_it_matters") or "")[:300] if economic else "",
        "mechanisms": list(dict.fromkeys(m for m in _list(raw.get("mechanisms")) if m in known_mech))[:2] if economic else [],
        "themes": list(dict.fromkeys(t for t in _list(raw.get("themes")) if t in known_themes))[:2] if economic else [],
        "new_theme": new_theme if economic else "",
        "sectors": sectors[:3] if economic else [],
    }


def analyse(title: str, snippet: str) -> dict | None:
    try:
        return validate(_ask(title, snippet))
    except Exception as exc:
        log.warning("story analysis failed: %s", str(exc)[:200])
        print(f"[story] analysis failed: {str(exc)[:160]}")
        return None


# ------------------------------------------------------------------ enrichment (no model involved)

@lru_cache(maxsize=1)
def media() -> dict:
    path = RESEARCH_DIR / "media.yaml"
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _case_entry(c: dict, shared: list[str] | None = None, theme: str = "") -> dict:
    extra = media().get(c["slug"], {})
    return {
        "slug": c["slug"], "title": c["title"], "period": c["period"]["display"], "summary": c["summary"],
        "differs": (c["sections"].get("limitations") or {}).get("text", ""),
        "shared": shared or [], "via_theme": theme,
        "image": extra.get("image"), "reading": extra.get("reading", []),
    }


def history_matches(mechanisms: list[str], limit: int = 3) -> list[dict]:
    """Cases that have the story's mechanisms as a primary feature, best first."""
    labels = research.mechanisms()["items"]
    found = []
    for c in research.cases():
        roles = {m["id"]: m["role"] for m in c["mechanisms"]}
        shared = [m for m in mechanisms if m in roles]
        if not any(roles[m] == "primary" for m in shared):
            continue
        score = sum(2 if roles[m] == "primary" else 1 for m in shared)
        found.append((score, _case_entry(c, [labels[m].get("label") or labels[m].get("name") for m in shared])))
    return [case for _, case in sorted(found, key=lambda x: -x[0])[:limit]]


@lru_cache(maxsize=1)
def topics() -> list[dict]:
    return yaml.safe_load((RESEARCH_DIR / "story_topics.yaml").read_text(encoding="utf-8"))


def _found(word: str, text: str) -> bool:
    """Whole-word match. Short capitals (AI, IA) keep their case."""
    flags = 0 if len(word) <= 3 and word.isupper() else re.I
    return re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text, flags) is not None


@lru_cache(maxsize=1)
def rules() -> dict:
    return yaml.safe_load((RESEARCH_DIR / "story_rules.yaml").read_text(encoding="utf-8"))


def rule_mechanisms(text: str) -> list[str]:
    return [m for m, words in rules()["mechanisms"].items() if any(_found(w, text) for w in words)]


def rule_sectors(text: str) -> list[dict]:
    return [{"sector": r["sector"], "direction": "unclear", "reason": r["channel"], "basis": "keyword"}
            for r in rules()["sectors"] if any(_found(w, text) for w in r["keywords"])]


def match_topics(text: str, limit: int = 3) -> list[dict]:
    """Themes and topics whose keywords appear in the text."""
    hits = [(sum(_found(k, text) for k in t["keywords"]), t) for t in topics()]
    return [t for n, t in sorted(hits, key=lambda x: -x[0]) if n][:limit]


def background_history(matched: list[dict], limit: int = 2) -> list[dict]:
    """Cases connected to the story's theme: background reading, not a parallel to the story itself."""
    themes = {t["slug"]: t for t in research.themes()}
    cases = {c["slug"]: c for c in research.cases()}
    out, seen = [], set()
    for t in matched:
        if "theme" in t:
            theme = themes[t["theme"]]
            title, slugs = theme.get("short_title", theme["title"]), [m["case"] for m in research.matches_for_theme(theme)]
        else:
            title, slugs = t["title"], t.get("cases", [])
        for slug in slugs[:1 if len(matched) > 1 else limit]:
            if slug not in seen and len(out) < limit:
                seen.add(slug)
                out.append(_case_entry(cases[slug], theme=title))
    return out


def named_companies(text: str) -> list[dict]:
    out = []
    for c in CAC40:
        names = ALIASES.get(c["name"], [c["name"]])
        # Case-sensitive on purpose: "Orange" the company, not the colour.
        if any(re.search(rf"(?<!\w){re.escape(n)}(?!\w)", text) for n in names):
            out.append({"ticker": c["ticker"], "name": c["name"], "sector": c["sector"]})
    return out


def enrich(title: str, snippet: str, analysis: dict) -> dict:
    text = f"{title} {snippet or ''}"
    matched = match_topics(text)
    economic = analysis.get("economic", False) or bool(matched)
    sectors = [{**s, "basis": "ai"} for s in analysis.get("sectors", [])]
    if economic:
        sectors += [r for r in rule_sectors(text) if r["sector"] not in {s["sector"] for s in sectors}]
    mechanisms = list(dict.fromkeys(analysis.get("mechanisms", []) + (rule_mechanisms(text) if economic else [])))
    exposure = [{**s, "companies": [{"ticker": c["ticker"], "name": c["name"]}
                                    for c in CAC40 if c["sector"] == s["sector"]]}
                for s in sectors[:4]]
    titles = {t["slug"]: t.get("short_title", t["title"]) for t in research.themes()}
    other = [t["title"] for t in matched if "title" in t]
    suggested = analysis.get("new_theme", "")
    if suggested and suggested.lower() not in {o.lower() for o in other}:
        other.append(suggested)
    return {
        "economic": economic,
        "summary": analysis.get("summary", ""),
        "why_it_matters": analysis.get("why_it_matters", ""),
        "themes": [{"slug": t["theme"], "title": titles[t["theme"]]} for t in matched if "theme" in t],
        "other_themes": other,
        "named": named_companies(text) if economic else [],
        "exposure": exposure,
        "history": history_matches(mechanisms) or background_history(matched),
    }


# ------------------------------------------------------------------ storage for French press articles

def _off_topic(article) -> bool:
    from services.rss_ingestion import is_off_topic
    return is_off_topic(article.url or "", article.title or "")


async def run(db, limit: int = 150) -> dict:
    """Analyse recent real articles that have no story analysis yet."""
    import asyncio
    from models import AIAnalysis, Article

    done = {r[0] for r in db.query(AIAnalysis.article_id).filter(
        AIAnalysis.provider.in_(STORED_PROVIDERS), AIAnalysis.prompt_version == VERSION).all()}
    rows = (db.query(Article)
            .filter(Article.is_synthetic == False, Article.is_duplicate == False)  # noqa: E712
            .order_by(Article.published_at.desc()).limit(limit * 4).all())
    todo = [a for a in rows if a.id not in done and not _off_topic(a)][:limit]
    saved = 0
    for a in todo:
        result = await asyncio.to_thread(analyse, a.title or "", a.content_snippet or "")
        if result is None:
            continue
        db.add(AIAnalysis(article_id=a.id, provider=f"{ai.PROVIDER}-story", model_name=ai._MODEL,
                          prompt_version=VERSION, information_cutoff=datetime.now(timezone.utc),
                          interpretations=json.dumps(result), raw_response=json.dumps(result),
                          human_review_required=True, is_valid=True))
        db.commit()
        saved += 1
    return {"processed": len(todo), "saved": saved}


def load(db, article_ids: list[int]) -> dict[int, dict]:
    from models import AIAnalysis
    if not article_ids:
        return {}
    rows = (db.query(AIAnalysis)
            .filter(AIAnalysis.article_id.in_(article_ids), AIAnalysis.provider.in_(STORED_PROVIDERS),
                    AIAnalysis.is_valid == True)  # noqa: E712
            .order_by(AIAnalysis.id).all())
    out = {}
    for r in rows:
        try:
            out[r.article_id] = json.loads(r.interpretations)
        except (TypeError, ValueError):
            continue
    return out


# ------------------------------------------------------------------ official releases (not stored in the database)

def analyse_stories(stories: list[dict], cache_path, limit: int = 200) -> int:
    """Attach a `story` block to each release or publisher item, caching model answers on disk."""
    try:
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    calls = 0
    for s in stories:
        key = f"{VERSION}:{s['id']}"
        if key not in cache and calls < limit and ai.groq_available():
            calls += 1
            result = analyse(s["title"], s.get("summary") or s.get("snippet") or "")
            if result is not None:
                cache[key] = result
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        if key in cache:
            s["story"] = enrich(s["title"], s.get("summary") or s.get("snippet") or "", cache[key])
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return calls
