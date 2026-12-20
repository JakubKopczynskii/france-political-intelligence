"""Company event studies, baselines, tiers, relevance and analogues (NVDA, AAPL, MBG.DE)."""
import json

import numpy as np
import pandas as pd
import pytest

from meridian import coverage as C
from meridian import equity as E
from meridian.paths import PUBLIC_DATA_DIR


# ------------------------------------------------------------------ research files

def test_company_research_is_valid():
    assert E.validate_research() == []


def test_every_event_has_a_known_company_a_timing_and_sources():
    for e in E.events():
        assert len(e["sources"]) >= 1
        for t, spec in e["companies"].items():
            assert t in E.companies()
            assert spec["timing"] in ("pre_market", "intraday", "after_close")
            assert spec["direction"] in ("adverse", "favourable", "mixed")


def test_only_the_three_companies_are_covered():
    assert set(E.companies()) == {"NVDA", "AAPL", "MBG.DE"}


# ------------------------------------------------------------------ event timing

def _calendar():
    # Mon 13 Jan 2020 .. Fri 24 Jan 2020 without Mon 20 Jan (holiday)
    days = [d for d in pd.bdate_range("2020-01-06", "2020-01-31") if d != pd.Timestamp("2020-01-20")]
    return pd.DatetimeIndex(days)


@pytest.mark.parametrize("date,timing,expected", [
    ("2020-01-14", "intraday", "2020-01-14"),
    ("2020-01-14", "pre_market", "2020-01-14"),
    ("2020-01-14", "after_close", "2020-01-15"),       # after the close: next session
    ("2020-01-18", "intraday", "2020-01-21"),          # Saturday: next trading day (Monday is a holiday)
    ("2020-01-20", "after_close", "2020-01-21"),       # holiday: next trading day, not the one after
    ("2020-01-17", "after_close", "2020-01-21"),       # Friday after the close
])
def test_event_day_follows_the_trading_calendar(date, timing, expected):
    idx = _calendar()
    pos = E.locate(idx, date, timing)
    assert idx[pos] == pd.Timestamp(expected)


def test_no_event_day_beyond_the_data_or_before_the_first_close():
    idx = _calendar()
    assert E.locate(idx, "2021-01-01", "intraday") is None
    assert E.locate(idx, "2019-01-01", "intraday") is None      # would be the first row: no earlier close


# ------------------------------------------------------------------ event study on synthetic prices

def _synthetic(monkeypatch, jump_day="2019-06-10", jump=0.10, beta=1.5, seed=1):
    idx = pd.bdate_range("2017-01-02", "2021-12-31")
    rng = np.random.default_rng(seed)
    bench_r = rng.normal(0.0004, 0.01, len(idx))
    stock_r = beta * bench_r + rng.normal(0, 0.004, len(idx))
    stock_r[idx.get_loc(pd.Timestamp(jump_day))] += jump
    bench_r[idx.get_loc(pd.Timestamp(jump_day))] = 0.0
    px = pd.Series(100 * np.cumprod(1 + stock_r), index=idx)
    bp = pd.Series(100 * np.cumprod(1 + bench_r), index=idx)
    data = {"nvda": px, "spx": bp, "sox": bp, "ndx": bp,
            "us_10y": pd.Series(3.0, index=idx), "vix": pd.Series(15.0, index=idx)}
    monkeypatch.setattr(E, "prices", lambda sid, start="1995-01-01": data[sid])
    return px, bp


def test_event_study_measures_the_jump_and_removes_beta_times_benchmark(monkeypatch):
    _synthetic(monkeypatch)
    ev = {"id": "x", "date": "2019-06-10", "kind": "policy",
          "companies": {"NVDA": {"role": "direct", "channels": ["export_controls"], "direction": "favourable", "timing": "intraday"}}}
    st = E.event_study("NVDA", ev)
    d0 = st["windows"]["d0"]
    assert d0["stock"] == pytest.approx(10.0, abs=1.5)
    assert st["market_models"]["spx"]["beta"] == pytest.approx(1.5, abs=0.15)
    assert d0["abnormal"]["spx"] == pytest.approx(d0["stock"] - st["market_models"]["spx"]["beta"] * d0["benchmarks"]["spx"], abs=0.02)
    assert st["market_models"]["spx"]["n"] == E.EST_DAYS


def test_beta_is_estimated_only_from_data_before_the_event(monkeypatch):
    px, bp = _synthetic(monkeypatch)
    ev_date = pd.Timestamp("2019-06-10")
    mm = E.market_model(px.pct_change(), bp.pct_change(), int(px.index.get_loc(ev_date)) - 1)
    assert pd.Timestamp(mm["end"]) <= ev_date - pd.tseries.offsets.BDay(E.EST_GAP - 1)
    assert pd.Timestamp(mm["start"]) < pd.Timestamp(mm["end"])


def test_after_close_event_is_measured_from_the_close_of_the_event_date(monkeypatch):
    px, _ = _synthetic(monkeypatch, jump_day="2019-06-11")
    ev = {"id": "y", "date": "2019-06-10", "kind": "policy",
          "companies": {"NVDA": {"role": "direct", "channels": ["export_controls"], "direction": "adverse", "timing": "after_close"}}}
    st = E.event_study("NVDA", ev)
    assert st["event_day"] == "2019-06-11" and st["base_date"] == "2019-06-10" and st["shifted"]
    assert st["windows"]["d0"]["stock"] == pytest.approx(10.0, abs=1.5)


def test_windows_beyond_the_data_are_missing_not_invented(monkeypatch):
    _synthetic(monkeypatch, jump_day="2021-12-01")
    ev = {"id": "z", "date": "2021-12-01", "kind": "policy",
          "companies": {"NVDA": {"role": "direct", "channels": ["export_controls"], "direction": "adverse", "timing": "intraday"}}}
    st = E.event_study("NVDA", ev)
    assert st["windows"]["c7"] is not None
    assert st["windows"]["c365"] is None and st["windows"]["c180"] is None


# ------------------------------------------------------------------ statistics and tiers

def test_bayes_shrinks_towards_zero_and_narrows():
    post = E.bayes_update([-10.0, -8.0, -12.0], prior_sd=5.0, noise_sd=5.0)
    assert -10 < post["posterior_mean"] < 0
    assert post["posterior_sd"] < 5.0
    wide = E.bayes_update([-10.0, -8.0, -12.0], prior_sd=10.0, noise_sd=5.0)
    assert wide["posterior_mean"] < post["posterior_mean"]     # weaker prior: closer to the data


def test_tier_b_needs_enough_events_and_tier_a_never_awarded():
    assert E.tier_for(2, 5) == ("D", "none")
    assert E.tier_for(E.MIN_CLASS_FOR_TIER_B, 0) == ("B", "own")
    assert E.tier_for(3, E.MIN_CLASS_FOR_TIER_B) == ("B", "pooled")
    for a in range(0, 30):
        for b in range(0, 30):
            assert E.tier_for(a, b)[0] != "A"


def test_summarise_ignores_missing_and_reports_n():
    s = E.summarise([1.0, None, -3.0, float("nan")])
    assert s["n"] == 2 and s["share_negative"] == 0.5
    assert E.summarise([]) is None


def test_baseline_is_reproducible_and_ordered(monkeypatch):
    _synthetic(monkeypatch)
    monkeypatch.setattr(E, "companies", lambda: {"NVDA": {"series": "nvda", "benchmarks": {"primary": "spx", "sector": "sox", "other": []}}})
    a, b = E.baseline("NVDA"), E.baseline("NVDA")
    assert a == b
    d = a["horizons"]["c30"]["stock"]
    assert d["p5"] < d["p25"] < d["median"] < d["p75"] < d["p95"]
    assert a["horizons"]["c365"]["stock"]["p95"] - a["horizons"]["c365"]["stock"]["p5"] > d["p95"] - d["p5"]


# ------------------------------------------------------------------ relevance

def test_export_controls_story_is_relevant_to_nvidia_not_mercedes():
    rel, _ = C.relevance("US tightens export controls on advanced chips headed to China", ["trade"])
    tickers = [r["ticker"] for r in rel]
    assert "NVDA" in tickers and "MBG.DE" not in tickers


def test_generic_guidance_word_without_the_company_name_is_not_relevant():
    rel, _ = C.relevance("Government issues new guidance on school meals", [])
    assert rel == []


def test_company_named_in_unrelated_story_is_not_relevant_without_a_category():
    rel, _ = C.relevance("Watch the 2026 MLS Cup live on Apple TV", [])
    assert rel == []


def test_one_macro_word_alone_is_not_enough():
    rel, _ = C.relevance("Treasury yields edge higher ahead of data", [])
    assert rel == []


def test_earnings_story_counts_only_when_company_is_named():
    rel, _ = C.relevance("Mercedes-Benz cuts outlook after weak China sales", ["corporate"])
    assert rel and rel[0]["ticker"] == "MBG.DE" and "guidance_earnings" in rel[0]["channels"]


def test_whole_word_matching_does_not_match_inside_words():
    assert not C._found("DMA", "Madmax and the dmaster")
    assert C._found("tariffs", "New tariffs announced")


def test_importance_shows_every_part_and_weights_sum_to_one():
    assert sum(C.IMPORTANCE_WEIGHTS.values()) == pytest.approx(1.0)


# ------------------------------------------------------------------ analogues

def _study(event_id, ticker, channels, kind="policy", regime=None):
    return {"event_id": event_id, "ticker": ticker, "channels": channels, "kind": kind, "direction": "adverse",
            "regime": regime or {"us_10y_pct": 4.0, "vix": 20}, "windows": {}, "event_day": "2024-01-02"}


def test_analogue_needs_a_shared_channel(monkeypatch):
    ev = E.events()[0]
    st = _study(ev["id"], "NVDA", ["export_controls"])
    assert C.analogues("NVDA", [], [st], {"us_10y_pct": 4.0, "vix": 20}) == []
    assert C.analogues("NVDA", ["china_demand"], [st], {"us_10y_pct": 4.0, "vix": 20}) == []


def test_analogue_explains_itself_and_states_why_it_may_fail():
    ev = next(e for e in E.events() if e["id"] == "nvda-2023-10-17-bis-rules")
    st = _study(ev["id"], "NVDA", ["export_controls", "us_china_trade"])
    out = C.analogues("NVDA", ["export_controls"], [st], {"us_10y_pct": 4.0, "vix": 20})
    assert out and out[0]["similarity"]["strength"] in ("strong", "moderate", "weak")
    assert out[0]["similarities"] and out[0]["may_fail"]
    assert set(out[0]["similarity"]["parts"]) == {"channels", "company", "kind", "market_regime"}


def test_different_market_regime_lowers_similarity():
    ev = next(e for e in E.events() if e["id"] == "nvda-2023-10-17-bis-rules")
    same = C.analogues("NVDA", ["export_controls"], [_study(ev["id"], "NVDA", ["export_controls"])], {"us_10y_pct": 4.0, "vix": 20})
    far = C.analogues("NVDA", ["export_controls"], [_study(ev["id"], "NVDA", ["export_controls"], regime={"us_10y_pct": 0.9, "vix": 55})],
                      {"us_10y_pct": 4.0, "vix": 20})
    assert same[0]["similarity"]["score"] > (far[0]["similarity"]["score"] if far else 0)


# ------------------------------------------------------------------ published data

def _pub(name):
    p = PUBLIC_DATA_DIR / "coverage" / name
    if not p.exists():
        pytest.skip(f"{name} not built")
    return json.loads(p.read_text(encoding="utf-8"))


def test_published_events_carry_indexed_paths_not_price_levels():
    data = _pub("events.json")
    for ev in data["events"]:
        for ob in ev["observations"]:
            assert ob["path"] and ob["path"][0]["k"] == -10
            row = next(r for r in ob["path"] if r["k"] == -1)
            assert row["stock"] == 100.0
            assert not any(k in ob for k in ("close", "prices", "levels"))


def test_published_stories_only_for_the_three_companies_and_never_tier_a():
    data = _pub("stories.json")
    for s in data["stories"]:
        assert s["relevance"] and all(r["ticker"] in E.companies() for r in s["relevance"])
        assert "snippet" not in s
    for imp in data["impacts"].values():
        for d in imp.values():
            assert d["tier"] in ("B", "D")
            for h in d["horizons"].values():
                assert h["tier"] in ("B", "C", "D")
                if h["tier"] == "B":
                    assert d["events_own"] >= E.MIN_CLASS_FOR_TIER_B or d["events_pooled"] >= E.MIN_CLASS_FOR_TIER_B


def test_published_validation_admits_small_samples():
    v = _pub("validation.json")
    assert v["reference_class_backtest"]["verdict"] in ("insufficient_sample", "evaluated")
    assert v["observations"] and set(v["observations"]) == set(E.companies())
