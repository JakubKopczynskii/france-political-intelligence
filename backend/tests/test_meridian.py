"""Tests for the Meridian engine: registry integrity, scoring, research matching, news pipeline, market maths,
forecast models and publishing rules. No network access: every test uses synthetic data or committed files."""
import json
import math
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

from meridian import forecasting, markets, news, registry, research
from meridian import series as S
from meridian.paths import PUBLIC_DATA_DIR, REGISTRY_FILE, RESOLUTIONS_FILE

NOW = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)


def _forecast(fid="MER-2026-0001", p=0.4, **kw):
    base = {"forecast_id": fid, "question": "Will X happen?", "resolution_criteria": "X per source Y",
            "resolution_deadline": "2027-01-31", "resolution_source": "Y", "horizon": "90d", "tier": "B",
            "type": "binary", "probability": p, "category": "rates", "baseline": {"probability": 0.5}}
    base.update(kw)
    return base


# ================================================================== registry

def test_registry_chain_and_snapshot_numbering(tmp_path):
    path = tmp_path / "registry.jsonl"
    a = registry.append_snapshot(_forecast(p=0.4), path=path, now=NOW)
    b = registry.append_snapshot(_forecast(p=0.55), path=path, now=NOW)
    assert a["snapshot"] == 1 and a["prev_hash"] is None and a["previous_probability"] is None
    assert b["snapshot"] == 2 and b["prev_hash"] == a["hash"] and b["previous_probability"] == 0.4
    assert registry.verify(registry.snapshots(path)) == []


def test_registry_rejects_changed_immutable_field(tmp_path):
    path = tmp_path / "registry.jsonl"
    registry.append_snapshot(_forecast(), path=path, now=NOW)
    with pytest.raises(ValueError, match="question"):
        registry.append_snapshot(_forecast(question="Something else?"), path=path, now=NOW)


def test_registry_verify_detects_tampering(tmp_path):
    path = tmp_path / "registry.jsonl"
    registry.append_snapshot(_forecast(p=0.4), path=path, now=NOW)
    registry.append_snapshot(_forecast(p=0.6), path=path, now=NOW)
    lines = path.read_text(encoding="utf-8").splitlines()
    rec = json.loads(lines[0])
    rec["probability"] = 0.9                       # rewrite history without re-hashing
    lines[0] = json.dumps(rec, sort_keys=True)
    rows = [json.loads(l) for l in lines]
    assert any("hash mismatch" in e for e in registry.verify(rows))
    rec["hash"] = registry.record_hash(rec)        # re-hash: the chain still breaks
    rows = [rec, json.loads(lines[1])]
    assert any("broken chain" in e for e in registry.verify(rows))


def test_check_append_only():
    old = "a\nb\n"
    assert registry.check_append_only(old, "a\nb\nc\n") == []
    assert registry.check_append_only(old, "a\n") == ["1 line(s) were removed"]
    assert registry.check_append_only(old, "a\nX\nc\n") == ["line 2 was modified"]


def test_resolution_rules(tmp_path):
    path = tmp_path / "res.jsonl"
    registry.append_resolution({"forecast_id": "MER-2026-0001", "outcome": 1}, path=path, now=NOW)
    with pytest.raises(ValueError, match="already resolved"):
        registry.append_resolution({"forecast_id": "MER-2026-0001", "outcome": 0}, path=path, now=NOW)
    with pytest.raises(ValueError, match="outcome"):
        registry.append_resolution({"forecast_id": "MER-2026-0002", "outcome": 0.7}, path=path, now=NOW)


def test_next_id():
    rows = [{"forecast_id": "MER-2026-0003"}, {"forecast_id": "MER-2025-0009"}]
    assert registry.next_id(rows, 2026) == "MER-2026-0004"
    assert registry.next_id(rows, 2027) == "MER-2027-0001"


def test_committed_registry_is_valid():
    """The real registry in the repo must always verify (CI also checks append-only against the base branch)."""
    assert registry.verify(registry.snapshots(REGISTRY_FILE)) == []
    for r in registry.resolutions(RESOLUTIONS_FILE):
        assert r["hash"] == registry.record_hash(r)


def test_committed_forecasts_have_methods_and_bounded_probabilities():
    for r in registry.snapshots(REGISTRY_FILE):
        assert r["tier"] in ("A", "B", "C", "D")
        assert r.get("method"), r["forecast_id"]
        if r["tier"] != "D":
            assert 0.0 < r["probability"] < 1.0


# ================================================================== scoring

def test_scoring_brier_logloss_and_baseline():
    snaps = [_forecast("MER-2026-0001", p=0.8), _forecast("MER-2026-0002", p=0.3),
             _forecast("MER-2026-0003", p=0.6, tier="D"), _forecast("MER-2026-0004", p=0.5)]
    res = [{"forecast_id": "MER-2026-0001", "outcome": 1}, {"forecast_id": "MER-2026-0002", "outcome": 1},
           {"forecast_id": "MER-2026-0003", "outcome": 1}, {"forecast_id": "MER-2026-0004", "outcome": "annulled"}]
    out = forecasting.score_forecasts(snaps, res)
    ov = out["overall"]
    assert ov["n"] == 2                                   # tier D unscored, annulled excluded
    assert ov["brier"] == pytest.approx(((0.8 - 1) ** 2 + (0.3 - 1) ** 2) / 2, abs=1e-4)
    assert ov["log_loss"] == pytest.approx((-math.log(0.8) - math.log(0.3)) / 2, abs=1e-4)
    assert ov["baseline_brier"] == pytest.approx(0.25)
    assert ov["skill_vs_baseline"] == pytest.approx(round(1 - ov["brier"] / 0.25, 3))
    assert sum(b["n"] for b in out["calibration"]) == 2
    assert out["min_sample_for_conclusions"] == 30


def test_scoring_uses_latest_snapshot():
    snaps = [_forecast(p=0.2), _forecast(p=0.9)]
    out = forecasting.score_forecasts(snaps, [{"forecast_id": "MER-2026-0001", "outcome": 1}])
    assert out["scored"][0]["p"] == 0.9


def test_horizon_bucket():
    assert forecasting.horizon_bucket(5) == "7d"
    assert forecasting.horizon_bucket(30) == "30d"
    assert forecasting.horizon_bucket(100) == "90d"
    assert forecasting.horizon_bucket(365) == "12m"


def test_next_business_day():
    assert forecasting.next_business_day(date(2026, 12, 12)) == date(2026, 12, 14)   # Saturday -> Monday


# ================================================================== recession model pieces

def test_recession_months_excludes_peak_includes_trough():
    months = forecasting.recession_months({"cycles": [{"peak": "2020-02", "trough": "2020-04"}]})
    assert months == {pd.Period("2020-03", "M"), pd.Period("2020-04", "M")}


def test_probit_recovers_sign():
    rng = np.random.default_rng(0)
    x = rng.normal(size=600)
    from scipy.stats import norm
    y = (rng.uniform(size=600) < norm.cdf(-1.0 - 1.2 * x)).astype(float)
    a, b = forecasting.probit_fit(x, y)
    assert b < -0.6 and a < -0.5


def test_nber_table_is_ordered():
    t = forecasting.nber_table()
    peaks = [c["peak"] for c in t["cycles"]]
    assert peaks == sorted(peaks)
    assert all(c["trough"] > c["peak"] for c in t["cycles"])


# ================================================================== research knowledge base

def test_research_content_validates():
    assert research.validate() == []


def test_every_case_is_labelled_as_draft_or_reviewed():
    for c in research.cases():
        assert c["review"]["status"] in ("ai_assisted_draft", "owner_reviewed", "expert_reviewed")


def test_date_keys_support_bce_and_uncertain_dates():
    assert research.date_key({"year": -200}) < research.date_key({"year": 1})
    assert research.date_key({"year": 1720, "month": 9}) > research.date_key({"year": 1720})
    assert research.format_year(-44) == "44 BCE"
    assert research.format_year(476) == "476 CE"
    assert research.format_year(1929) == "1929"
    years = [research.date_key(c["period"]["start"]) for c in research.cases()]
    assert years == sorted(years)


def _theme(mechs, attrs=None):
    return {"slug": "t", "mechanisms": [{"id": m, "role": r} for m, r in mechs], "attributes": attrs or {}}


def test_match_levels_and_critical_cap():
    mech_ids = list(research.mechanisms()["items"].keys())[:3]
    case = {"slug": "c", "mechanisms": [{"id": m, "role": "primary"} for m in mech_ids], "attributes": {}}
    strong = research.match(_theme([(m, "primary") for m in mech_ids]), case)
    assert strong["score"] == 6.0 and strong["level"] == "strong"
    weak = research.match(_theme([(mech_ids[0], "secondary")]), case)
    assert weak["level"] == "weak"

    rules = research.attributes().get("critical_rules", [])
    if not rules:
        pytest.skip("no critical rules defined")
    rule = rules[0]
    a = rule["attribute"]
    values = list(research.attributes()["attributes"][a]["values"].keys())
    groups = rule.get("groups") or {}
    group_of = {v: g for g, vals in groups.items() for v in vals}
    pair = next(((x, y) for x in values for y in values if group_of.get(x, x) != group_of.get(y, y)), None)
    assert pair, "critical rule needs two values in different groups"
    trig = rule["when_mechanisms"][0]
    ids = [trig] + [m for m in mech_ids if m != trig][:2]
    case2 = {"slug": "c2", "mechanisms": [{"id": m, "role": "primary"} for m in ids], "attributes": {a: pair[1]}}
    capped = research.match(_theme([(m, "primary") for m in ids], {a: pair[0]}), case2)
    assert capped["critical_differences"] and capped["level"] == "partial"


def test_attribute_groups_avoid_false_critical_mismatch():
    rule = next((r for r in research.attributes().get("critical_rules", []) if r.get("groups")), None)
    if not rule:
        pytest.skip("no grouped rule")
    a = rule["attribute"]
    group_vals = next(v for v in rule["groups"].values() if len(v) >= 2)
    trig = rule["when_mechanisms"][0]
    case = {"slug": "c", "mechanisms": [{"id": trig, "role": "primary"}], "attributes": {a: group_vals[1]}}
    out = research.match(_theme([(trig, "primary")], {a: group_vals[0]}), case)
    assert out["critical_differences"] == []


def test_every_theme_has_a_match():
    for th in research.themes():
        assert research.matches_for_theme(th, include_weak=True), th["slug"]


# ================================================================== news pipeline

def _story(title, publisher="A", kind="publisher", hours_ago=1, url=None, regions=None, cats=None):
    return news.Story(id=title[:8], title=title, url=url or f"https://example.org/{abs(hash(title))}",
                      publisher=publisher, source_id=publisher.lower(), source_kind=kind,
                      published_at=(NOW - timedelta(hours=hours_ago)).isoformat(), summary=None,
                      regions=regions or [], categories=cats or [], information_type="reported")


def test_safe_url_and_clean_text():
    assert news.safe_url("https://ecb.europa.eu/x") == "https://ecb.europa.eu/x"
    assert news.safe_url("javascript:alert(1)") is None
    assert news.safe_url("http://insecure.example") is None
    assert news.clean_text("<b>Rates</b> &amp; <script>x</script>bonds") == "Rates & x bonds"


def test_classification():
    cats = news.classify_categories("Fed raises interest rates as inflation persists")
    assert cats and any(c in cats for c in ("monetary_policy", "inflation"))
    assert "UK" in news.classify_regions("Bank of England holds Bank Rate")


def test_cluster_merges_same_event_and_prefers_official():
    s1 = _story("ECB raises key interest rates by 25 basis points", publisher="ECB", kind="official", hours_ago=5)
    s2 = _story("ECB raises key interest rates by 25 basis points again", publisher="Paper", hours_ago=2)
    s3 = _story("China property sales slump further", publisher="Paper", hours_ago=2)
    leads = news.cluster([s2, s1, s3])
    assert len(leads) == 2
    lead = next(l for l in leads if "ECB" in l.title)
    assert lead.publisher == "ECB" and lead.also_reported_by[0]["publisher"] == "Paper"


def test_link_themes_rules():
    th = {"slug": "uk", "match": {"regions": ["UK"], "keywords_any": ["gilt"], "keywords_none": ["football"]}}
    assert news.link_themes(_story("Gilt yields jump", regions=["UK"]), [th]) == ["uk"]
    assert news.link_themes(_story("Gilt yields jump", regions=["US"]), [th]) == []
    assert news.link_themes(_story("Gilt football club", regions=["UK"]), [th]) == []


def test_significance_bounds_and_routine_downweight():
    key = _story("FOMC statement: rates unchanged", kind="official", cats=["monetary_policy"])
    routine = _story("Weekly bulletin: rates unchanged", kind="official", cats=["monetary_policy"])
    for s in (key, routine):
        news.score(s, NOW)
        assert 0 <= s.significance <= 100
    old = _story("FOMC statement: rates unchanged", kind="official", cats=["monetary_policy"], hours_ago=24 * 10)
    news.score(old, NOW)
    assert old.significance < key.significance


# ================================================================== market maths and parsers

def _spec(unit):
    return S.SeriesSpec(id="x", label="x", unit="u", frequency="daily", provider="test", source_id="t",
                        redistribution="full", region="US", asset_class="rates", params={}, change_unit=unit)


def test_change_units():
    assert markets.change(_spec("bp"), 4.00, 4.25) == pytest.approx(25.0)
    assert markets.change(_spec("pp"), 3.0, 3.6) == pytest.approx(0.6)
    assert markets.change(_spec("pct"), 100, 110) == pytest.approx(10.0)


def test_event_window_changes():
    idx = pd.bdate_range("2024-01-01", periods=40)
    s = pd.Series(np.arange(100, 140, dtype=float), index=idx)
    out = markets.event_window_changes(s, _spec("pct"), "2024-01-03")
    assert out["base_date"] == "2024-01-02"          # last close strictly before the event
    assert out["1d"] == pytest.approx(round((102 / 101 - 1) * 100, 2))
    assert out["20d"] == pytest.approx(round((121 / 101 - 1) * 100, 2))
    assert markets.event_window_changes(s, _spec("pct"), "1990-01-01") is None


def test_ols_recovers_coefficients():
    rng = np.random.default_rng(1)
    X = rng.normal(size=(400, 2))
    y = 0.5 + 2.0 * X[:, 0] - 1.0 * X[:, 1] + rng.normal(scale=0.1, size=400)
    fit = markets.ols(y, X)
    assert fit["beta"] == pytest.approx([0.5, 2.0, -1.0], abs=0.05)
    assert fit["r2"] > 0.98


def test_summarise():
    out = markets.summarise([1.0, -2.0, 3.0])
    assert out == {"n": 3, "median": 1.0, "min": -2.0, "max": 3.0, "share_negative": 0.33}
    assert markets.summarise([]) is None


def test_eia_parser_handles_holidays():
    html = ("<table><tr><td>2024 Dec-23 to Dec-27</td><td>73.1</td><td>73.5</td><td>&nbsp;</td>"
            "<td>74.0</td><td>74.2</td></tr></table>")
    s = S.parse_eia_weekly_table(html)
    assert list(s.index.strftime("%Y-%m-%d")) == ["2024-12-23", "2024-12-24", "2024-12-26", "2024-12-27"]
    assert s.loc["2024-12-26"] == 74.0


def test_staleness():
    spec = _spec("bp")
    _, stale = S.staleness_days(spec, pd.Timestamp("2026-11-01"), date(2026, 12, 1))
    assert stale
    _, fresh = S.staleness_days(spec, pd.Timestamp("2026-11-30"), date(2026, 12, 1))
    assert not fresh


def test_derived_only_series_are_yahoo():
    for spec in S.SERIES.values():
        if spec.provider == "yahoo":
            assert spec.redistribution == "derived_only", spec.id


# ================================================================== publishing rules

def test_strip_publisher_text():
    from meridian.publish import strip_publisher_text
    out = strip_publisher_text({"articles": [{"title": "T", "content_snippet": "body text", "n": 1}]})
    assert out == {"articles": [{"title": "T", "content_snippet": "", "n": 1}]}


def _published(rel):
    p = PUBLIC_DATA_DIR / rel
    if not p.exists():
        pytest.skip(f"{rel} not built")
    return json.loads(p.read_text(encoding="utf-8"))


def test_published_markets_never_contain_derived_only_levels():
    data = _published("markets.json")
    rows = data["series"]
    assert rows
    for r in rows:
        if r.get("redistribution") != "full":
            assert "value" not in r and "history" not in r, r["id"]


def test_published_france_snapshot_has_only_demo_portfolio():
    manifest = _published("manifest.json")
    demo_id = (manifest.get("france") or {}).get("demo_portfolio_id")
    folder = PUBLIC_DATA_DIR / "api" / "portfolio"
    if not folder.exists():
        pytest.skip("France snapshot not built")
    ids = {p.stem for p in folder.glob("*.json")} | {p.name for p in folder.iterdir() if p.is_dir()}
    assert ids <= {"demo", str(demo_id)}
    news_file = PUBLIC_DATA_DIR / "api" / "news.json"
    if news_file.exists():
        assert all(not a.get("content_snippet") for a in json.loads(news_file.read_text(encoding="utf-8"))["articles"])
