"""Big Cycle context: measured indicators next to hand-written interpretation, never combined into a score.

Reads research/bigcycle.yaml. Every number comes from a series this project already loads; derived_only series (Yahoo)
publish only their change, never their level. Interpretation text is separate and labelled as opinion on the page.
"""
from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache

import pandas as pd
import yaml

from meridian import equity as E
from meridian import series as S
from meridian.paths import RESEARCH_DIR


@lru_cache(maxsize=1)
def config() -> dict:
    return yaml.safe_load((RESEARCH_DIR / "bigcycle.yaml").read_text(encoding="utf-8"))


def validate() -> list[str]:
    cfg, problems = config(), []
    chans = E.channels()
    for d in cfg["dimensions"]:
        for m in d["measured"]:
            for k in ("series", "a", "b"):
                if k in m and m[k] not in S.SERIES:
                    problems.append(f"bigcycle {m['id']}: unknown series {m[k]}")
        if set(d["interpretation"]) != set(E.companies()):
            problems.append(f"bigcycle {d['id']}: interpretation must cover every company")
    for c, dims in cfg["channel_dimensions"].items():
        if c not in chans:
            problems.append(f"bigcycle channel_dimensions: unknown channel {c}")
        for x in dims:
            if x not in {d["id"] for d in cfg["dimensions"]}:
                problems.append(f"bigcycle channel_dimensions: unknown dimension {x}")
    return problems


def _at(s: pd.Series, days: int) -> float | None:
    ref = s.index[-1] - pd.Timedelta(days=days)
    past = s[s.index <= ref]
    return float(past.iloc[-1]) if len(past) else None


def _measure(m: dict) -> dict:
    base = {"id": m["id"], "label": m["label"], "unit": m["unit"], "read": m["read"]}
    try:
        if m["kind"] == "spread":
            a, b = E.prices(m["a"], "2000-01-01"), E.prices(m["b"], "2000-01-01")
            s = (a - b.reindex(a.index, method="ffill")).dropna()
            past = _at(s, 365)
            return {**base, "value": round(float(s.iloc[-1]), 2), "change_1y": None if past is None else round(float(s.iloc[-1]) - past, 2),
                    "change_unit": "pp", "as_of": s.index[-1].date().isoformat(), "level_published": True}
        sid = m["series"]
        s = E.prices(sid, "2000-01-01")
        spec = S.SERIES[sid]
        past = _at(s, 365)
        derived = spec.redistribution == "derived_only"
        if m["kind"] == "change_1y":
            ch = None if past is None else round((float(s.iloc[-1]) / past - 1) * 100, 1)
            return {**base, "value": None, "change_1y": ch, "change_unit": "%", "as_of": s.index[-1].date().isoformat(), "level_published": False}
        ch = None if past is None else round(float(s.iloc[-1]) - past, 2)
        return {**base, "value": None if derived else round(float(s.iloc[-1]), 2), "change_1y": ch,
                "change_unit": "pp" if m["unit"] in ("%", "pp") else "index points" if m["unit"] == "index" else "points",
                "as_of": s.index[-1].date().isoformat(), "level_published": not derived}
    except Exception as exc:
        return {**base, "value": None, "change_1y": None, "error": f"{type(exc).__name__}: {exc}", "as_of": None, "level_published": False}


def build() -> dict:
    cfg = config()
    dims = []
    for d in cfg["dimensions"]:
        dims.append({"id": d["id"], "label": d["label"], "question": d["question"],
                     "measured": [_measure(m) for m in d["measured"]], "not_collected": d["not_collected"],
                     "interpretation": d["interpretation"]})
    return {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "dimensions": dims,
            "channel_dimensions": cfg["channel_dimensions"],
            "notes": ["A context lens, not a model: no score, no regime label and no forecast is derived from it.",
                      "Measured rows come from series the project holds. Dimensions with no measured row (internal order) are not measured at all.",
                      "Interpretation is the author's reasoning about why a dimension may matter for a company; it is opinion, not data.",
                      "Only dimensions linked to a story's channels are shown with that story."]}
