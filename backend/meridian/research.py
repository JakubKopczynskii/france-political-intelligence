"""
Curated research: mechanisms, structural attributes, bibliography, historical cases and Themes.

All research lives in reviewed YAML under research/. This module loads it, validates it (every claim
section must cite a known reference; every mechanism and attribute value must exist) and implements the
transparent mechanism-matching rule described in docs/GLOBAL_INTELLIGENCE_ARCHITECTURE.md §5.2.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from meridian.paths import RESEARCH_DIR

CASE_SECTIONS = [
    ("context", "Historical context"),
    ("initial_conditions", "Initial conditions"),
    ("causes", "Principal causes"),
    ("triggers", "Triggering events"),
    ("responses", "Government and institutional responses"),
    ("monetary_fiscal", "Monetary and fiscal circumstances"),
    ("market_consequences", "Financial market consequences"),
    ("social_effects", "Effects on society and economic conditions"),
    ("winners_losers", "Winners and losers"),
    ("short_term_outcome", "Short-term outcome"),
    ("long_term_outcome", "Long-term outcome"),
    ("spillovers", "Consequences for other economies"),
    ("subsequent_decades", "What followed in subsequent decades"),
    ("lessons", "Lessons"),
    ("limitations", "Limitations of this comparison"),
]
EVIDENCE_LEVELS = ("high", "medium", "low")
ROLE_POINTS = {("primary", "primary"): 2.0, ("primary", "secondary"): 1.0, ("secondary", "primary"): 1.0,
               ("secondary", "secondary"): 0.5}
ATTRIBUTE_POINT = 0.5
STRONG_THRESHOLD = 5.0
PARTIAL_THRESHOLD = 2.5
MATCHING_DOC = (
    "Each shared mechanism scores 2 points if it is primary in both the theme and the case, 1 if primary in one "
    "and secondary in the other, 0.5 if secondary in both. Each matching structural attribute adds 0.5. "
    "Strong ≥ 5, Partial ≥ 2.5, otherwise Weak. A critical mismatch (research/attributes.yaml critical_rules) "
    "caps the level at Partial. Levels are ordinal; no similarity percentage is published."
)


def _load(path: Path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache(maxsize=1)
def mechanisms() -> dict:
    data = _load(RESEARCH_DIR / "mechanisms.yaml")
    return {"families": data["families"], "items": {m["id"]: m for m in data["mechanisms"]}}


@lru_cache(maxsize=1)
def attributes() -> dict:
    return _load(RESEARCH_DIR / "attributes.yaml")


@lru_cache(maxsize=1)
def bibliography() -> dict[str, dict]:
    return {r["id"]: r for r in _load(RESEARCH_DIR / "sources" / "bibliography.yaml")["references"]}


@lru_cache(maxsize=1)
def cases() -> list[dict]:
    out = [_load(p) for p in sorted((RESEARCH_DIR / "cases").glob("*.yaml"))]
    return sorted(out, key=lambda c: date_key(c["period"]["start"]))


@lru_cache(maxsize=1)
def themes() -> list[dict]:
    return [_load(p) for p in sorted((RESEARCH_DIR / "themes").glob("*.yaml"))]


def date_key(d: dict) -> tuple:
    """Sortable key for historical dates. `year` is signed (negative = BCE, no year 0)."""
    return (int(d["year"]), int(d.get("month") or 0), int(d.get("day") or 0))


def format_year(year: int) -> str:
    return f"{-year} BCE" if year < 0 else (f"{year} CE" if year < 1000 else str(year))


# ------------------------------------------------------------------ validation

def validate() -> list[str]:
    """Return a list of problems (empty list = valid). Used by tests and before publishing."""
    errors: list[str] = []
    mech = mechanisms()["items"]
    attrs = attributes()["attributes"]
    bib = bibliography()
    for m in mech.values():
        if m["family"] not in mechanisms()["families"]:
            errors.append(f"mechanism {m['id']}: unknown family {m['family']}")

    def check_attrs(owner: str, values: dict):
        for k, v in (values or {}).items():
            if k not in attrs:
                errors.append(f"{owner}: unknown attribute {k}")
            elif v not in attrs[k]["values"]:
                errors.append(f"{owner}: invalid value {v!r} for {k}")

    def check_mechs(owner: str, items: list):
        if not items:
            errors.append(f"{owner}: no mechanisms")
        for m in items or []:
            if m["id"] not in mech:
                errors.append(f"{owner}: unknown mechanism {m['id']}")
            if m.get("role") not in ("primary", "secondary"):
                errors.append(f"{owner}: mechanism {m['id']} has invalid role")

    slugs = set()
    for c in cases():
        owner = f"case {c.get('slug')}"
        if c["slug"] in slugs:
            errors.append(f"{owner}: duplicate slug")
        slugs.add(c["slug"])
        for key in ("title", "period", "summary", "regions", "evidence_overall", "review"):
            if not c.get(key):
                errors.append(f"{owner}: missing {key}")
        p = c.get("period", {})
        if "year" not in p.get("start", {}) or "year" not in p.get("end", {}) or not p.get("display"):
            errors.append(f"{owner}: period needs start.year, end.year and display")
        elif date_key(p["start"]) > date_key(p["end"]):
            errors.append(f"{owner}: period starts after it ends")
        if p.get("start", {}).get("year") == 0:
            errors.append(f"{owner}: year 0 does not exist in historical dating")
        check_mechs(owner, c.get("mechanisms"))
        check_attrs(owner, c.get("attributes"))
        for key, _label in CASE_SECTIONS:
            sec = (c.get("sections") or {}).get(key)
            if not sec or not sec.get("text"):
                errors.append(f"{owner}: missing section {key}")
                continue
            if sec.get("evidence") not in EVIDENCE_LEVELS:
                errors.append(f"{owner}: section {key} has invalid evidence grade")
            if not sec.get("citations"):
                errors.append(f"{owner}: section {key} has no citation")
            for cid in sec.get("citations", []):
                if cid not in bib:
                    errors.append(f"{owner}: section {key} cites unknown reference {cid}")
        for f in c.get("key_facts", []):
            if f.get("citation") not in bib:
                errors.append(f"{owner}: key fact {f.get('label')!r} cites unknown reference")

    case_slugs = {c["slug"] for c in cases()}
    from meridian.series import SERIES
    for t in themes():
        owner = f"theme {t.get('slug')}"
        for key in ("title", "at_a_glance", "why_it_matters", "investor_view", "research_view", "scenarios",
                    "match", "review"):
            if not t.get(key):
                errors.append(f"{owner}: missing {key}")
        check_mechs(owner, t.get("mechanisms"))
        check_attrs(owner, t.get("attributes"))
        for ind in t.get("indicators", []):
            if ind["series"] not in SERIES:
                errors.append(f"{owner}: unknown indicator series {ind['series']}")
        for sp in t.get("spreads", []):
            for k in ("a", "b"):
                if sp[k] not in SERIES:
                    errors.append(f"{owner}: spread {sp['id']} uses unknown series {sp[k]}")
        for name in ("bull", "base", "bear"):
            sc = (t.get("scenarios") or {}).get(name)
            if not sc:
                errors.append(f"{owner}: missing {name} scenario")
                continue
            for step in sc.get("chain", []):
                if step.get("type") not in ("observed", "historical", "assumption"):
                    errors.append(f"{owner}: {name} chain step has invalid type")
                if step.get("type") == "historical" and step.get("ref") not in case_slugs:
                    errors.append(f"{owner}: {name} chain cites unknown case {step.get('ref')}")
                if step.get("type") == "observed" and step.get("series") not in SERIES:
                    errors.append(f"{owner}: {name} observed step needs a known series")
            for f in (sc.get("shocks") or {}):
                if f not in t.get("factor_model", {}).get("factors", []):
                    errors.append(f"{owner}: {name} shock {f} is not a model factor")
        for ep in t.get("event_study", {}).get("episodes", []):
            if not ep.get("date") or not ep.get("label"):
                errors.append(f"{owner}: event-study episode needs date and label")
        for a in t.get("event_study", {}).get("assets", []) + t.get("factor_model", {}).get("assets", []) + \
                t.get("factor_model", {}).get("factors", []):
            if a not in SERIES:
                errors.append(f"{owner}: unknown series {a}")
    return errors


# ------------------------------------------------------------------ matching

def match(theme: dict, case: dict) -> dict:
    """Transparent mechanism-overlap match between a Theme and a historical case."""
    mech = mechanisms()["items"]
    attr_def = attributes()
    t_roles = {m["id"]: m["role"] for m in theme["mechanisms"]}
    c_roles = {m["id"]: m["role"] for m in case["mechanisms"]}
    shared = []
    score = 0.0
    for mid in t_roles.keys() & c_roles.keys():
        pts = ROLE_POINTS[(t_roles[mid], c_roles[mid])]
        score += pts
        shared.append({"id": mid, "label": mech[mid]["label"], "theme_role": t_roles[mid],
                       "case_role": c_roles[mid], "points": pts})
    shared.sort(key=lambda x: -x["points"])

    t_attr, c_attr = theme.get("attributes", {}), case.get("attributes", {})
    same, different = [], []
    for k, spec in attr_def["attributes"].items():
        if k in t_attr and k in c_attr:
            row = {"attribute": k, "label": spec["label"], "theme": spec["values"][t_attr[k]],
                   "case": spec["values"][c_attr[k]]}
            if t_attr[k] == c_attr[k]:
                score += ATTRIBUTE_POINT
                same.append(row)
            else:
                different.append(row)

    critical = []
    shared_ids = {s["id"] for s in shared}
    for rule in attr_def.get("critical_rules", []):
        a = rule["attribute"]
        groups = rule.get("groups") or {}
        group_of = {v: g for g, vals in groups.items() for v in vals}

        def differs(x, y):
            return group_of.get(x, x) != group_of.get(y, y)

        if shared_ids & set(rule["when_mechanisms"]) and a in t_attr and a in c_attr and differs(t_attr[a], c_attr[a]):
            critical.append({"attribute": a, "label": attr_def["attributes"][a]["label"], "reason": rule["reason"],
                             "theme": attr_def["attributes"][a]["values"][t_attr[a]],
                             "case": attr_def["attributes"][a]["values"][c_attr[a]]})

    if score >= STRONG_THRESHOLD:
        level = "strong"
    elif score >= PARTIAL_THRESHOLD:
        level = "partial"
    else:
        level = "weak"
    if critical and level == "strong":
        level = "partial"
    return {"case": case["slug"], "theme": theme["slug"], "level": level, "score": round(score, 2),
            "shared_mechanisms": shared, "same_attributes": same, "different_attributes": different,
            "critical_differences": critical, "evidence": case.get("evidence_overall")}


def matches_for_theme(theme: dict, include_weak: bool = False) -> list[dict]:
    rows = [match(theme, c) for c in cases()]
    rows = [r for r in rows if r["shared_mechanisms"] and (include_weak or r["level"] != "weak")]
    order = {"strong": 0, "partial": 1, "weak": 2}
    return sorted(rows, key=lambda r: (order[r["level"]], -r["score"]))
