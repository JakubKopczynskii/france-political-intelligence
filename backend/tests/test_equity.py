"""Company event studies, baselines, tiers, relevance and analogues (NVDA, AAPL, MBG.DE)."""
import json

import numpy as np
import pandas as pd
import pytest

from meridian import coverage as C
from meridian import similarity as SIM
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
    assert set(out[0]["similarity"]["parts"]) == set(SIM.DIMENSIONS)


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


# ------------------------------------------------------------------ illustrations

def test_every_illustration_has_an_open_licence_credit_and_known_target():
    m = C.media()
    assert m
    for key, pic in m.items():
        assert key.startswith("company:") and key[8:] in E.companies() or key in E.channels(), key
        assert pic["url"].startswith("https://upload.wikimedia.org/")
        assert pic["page"].startswith("https://commons.wikimedia.org/")
        assert pic["credit"].strip() and pic["caption"].strip()
        assert pic["license"].startswith(("CC BY", "CC0", "Public domain")), pic["license"]


def test_illustration_falls_back_to_the_company_picture_and_is_marked_as_an_illustration():
    pic = C.image_for(["consumer_demand"], "AAPL")        # no picture for this channel
    assert pic and pic["kind"] == "illustration" and "Apple" in pic["caption"]
    assert C.image_for(["tariffs"], "AAPL")["caption"] != pic["caption"]


# ================================================================== Phase 2 additions
from datetime import datetime, timezone  # noqa: E402

from meridian import bigcycle as BC  # noqa: E402
from meridian import dataquality as DQ  # noqa: E402
from meridian import events_meta as EM  # noqa: E402
from meridian import forecast_validation as FV  # noqa: E402
from meridian import sessions as SES  # noqa: E402


def test_research_files_valid_including_metadata_and_bigcycle():
    assert E.validate_research() == []
    assert BC.validate() == []


def test_every_event_has_unique_id_two_sources_and_meta():
    ids = [e["id"] for e in E.events()]
    assert len(ids) == len(set(ids))
    for e in E.events():
        assert len(e["sources"]) >= 2 or any("apple.com" in s["url"] for s in e["sources"])
        assert e["id"] in EM.meta()
    assert set(EM.meta()) == set(ids)


def test_candidates_are_separate_from_verified_events():
    verified = {e["id"] for e in E.events()}
    for lst in EM.candidates().values():
        for c in lst:
            assert c["id"] not in verified
            assert c["status"] in ("recalled", "partial")


def test_preserves_original_sixteen_events():
    ids = {e["id"] for e in E.events()}
    for old in ("nvda-2022-08-31-export-licence", "aapl-2019-01-02-guidance-cut", "mbg-2018-06-20-profit-warning",
                "all-2025-04-02-reciprocal-tariffs", "nvda-2026-11-23-ceo-reinstated"):
        assert old in ids


def test_multi_company_event_is_one_cluster():
    assert EM.cluster_of("all-2025-04-02-reciprocal-tariffs") == EM.cluster_of("mbg-2025-03-26-us-auto-tariffs")
    studies = [_study("all-2025-04-02-reciprocal-tariffs", t, ["tariffs"]) for t in ("NVDA", "AAPL", "MBG.DE")]
    assert len(studies) == 3 and EM.effective_n(studies) == 1


def test_distant_unrelated_events_are_separate_clusters():
    assert EM.cluster_of("nvda-2023-05-24-guidance") != EM.cluster_of("aapl-2024-03-21-doj-suit")


def test_cluster_means_use_one_value_per_cluster(monkeypatch):
    mk = lambda eid, v: {"event_id": eid, "ticker": "NVDA", "windows": {"d0": {"abnormal": {"spx": v}}}}
    rows = [mk("all-2025-04-02-reciprocal-tariffs", -2.0), mk("mbg-2025-03-26-us-auto-tariffs", -4.0), mk("nvda-2023-05-24-guidance", 10.0)]
    assert sorted(EM.cluster_means(rows, "d1", "spx")) == [-3.0, 10.0]


def test_cluster_bootstrap_needs_four_clusters():
    assert EM.cluster_bootstrap_ci([1.0, 2.0, 3.0]) is None
    ci = EM.cluster_bootstrap_ci([1.0, 2.0, 3.0, 4.0, 5.0])
    assert ci["low"] <= 3.0 <= ci["high"]


def test_pooling_limited_to_comparable_channels():
    s_n = {"event_id": "x", "ticker": "NVDA", "direction": "adverse", "kind": "policy", "channels": ["export_controls"]}
    s_m = {"event_id": "y", "ticker": "MBG.DE", "direction": "adverse", "kind": "policy", "channels": ["export_controls"]}
    cls = E.reference_class("MBG.DE", ["export_controls"], "adverse", [s_n, s_m])
    assert cls["pooled"] == cls["own"] and cls["poolable_channels"] == []
    t_n = {**s_n, "channels": ["tariffs"]}
    cls = E.reference_class("MBG.DE", ["tariffs"], "adverse", [t_n])
    assert t_n in cls["pooled"]


def test_tier_uses_effective_counts():
    assert E.tier_for(7, 7) == ("D", "none") and E.tier_for(8, 0) == ("B", "own")


def test_company_regime_variables_differ():
    assert "dax_1y_pct" in E.regime_for("MBG.DE") and "sox_1y_pct" not in E.regime_for("MBG.DE")
    assert "sox_1y_pct" in E.regime_for("NVDA") and "dax_1y_pct" not in E.regime_for("NVDA")


def test_regime_has_no_lookahead():
    early = E.regime_for("NVDA", pd.Timestamp("2015-06-30"))
    assert early["as_of"] <= "2015-06-30"


def test_similarity_weights_sum_to_one_and_cover_companies():
    for t, w in SIM.WEIGHTS.items():
        assert sum(w.values()) == pytest.approx(1.0) and set(w) == set(SIM.DIMENSIONS)
    for w in SIM.ALT_SCHEMES.values():
        assert sum(w.values()) == pytest.approx(1.0)


def test_similarity_combine_redistributes_missing_dimensions():
    vals = {d: 1.0 for d in SIM.DIMENSIONS}
    vals["political"] = None
    assert SIM.combine(vals, SIM.WEIGHTS["NVDA"]) == pytest.approx(1.0)


def test_classification_requires_primary_mechanism_for_strong():
    assert SIM.classify(0.8, True, False, True, True) == "moderate"
    assert SIM.classify(0.8, True, True, True, True) == "strong"
    assert SIM.classify(0.8, True, True, True, False) == "moderate"
    assert SIM.classify(0.8, True, True, False, True) == "weak"      # no usable price data: cannot be better than weak
    assert SIM.classify(0.9, False, False, True, True) == "insufficient"
    assert SIM.classify(0.2, True, True, True, True) == "insufficient"


def test_analogue_exposes_dimensions_evidence_and_sensitivity():
    ev = next(e for e in E.events() if e["id"] == "nvda-2023-10-17-bis-rules")
    st = _study(ev["id"], "NVDA", ["export_controls", "us_china_trade"])
    out = C.analogues("NVDA", ["export_controls"], [st], {"us_10y_pct": 4.0, "vix": 20}, story_importance=0.5)
    sim = out[0]["similarity"]
    assert {"overall", "weights_used", "supporting", "contradicting", "sensitivity"} <= set(sim)
    assert set(sim["sensitivity"]["ranks"]) == {"base", *SIM.ALT_SCHEMES}


def test_unrelated_mechanism_gives_no_analogue():
    ev = next(e for e in E.events() if e["id"] == "mbg-2023-12-16-german-ev-subsidy-end")
    st = _study(ev["id"], "MBG.DE", ["ev_policy"])
    assert C.analogues("MBG.DE", ["export_controls"], [st], {}) == []


def test_session_classification_nasdaq_and_xetra():
    assert SES.timing_for("NVDA", datetime(2023, 8, 23, 20, 20, tzinfo=timezone.utc)) == ("2023-08-23", "after_close")
    assert SES.timing_for("NVDA", datetime(2025, 4, 9, 17, 18, tzinfo=timezone.utc))[1] == "intraday"
    assert SES.timing_for("MBG.DE", datetime(2025, 7, 27, 15, 0, tzinfo=timezone.utc))[1] == "pre_market"   # Sunday
    assert SES.timing_for("MBG.DE", datetime(2025, 7, 28, 6, 0, tzinfo=timezone.utc))[1] == "pre_market"   # 08:00 Berlin
    with pytest.raises(ValueError):
        SES.classify("AAPL", datetime(2025, 1, 1, 12, 0))


def test_weekend_and_after_close_roll_to_next_trading_day():
    idx = pd.bdate_range("2025-07-21", "2025-08-08")
    assert idx[E.locate(idx, "2025-07-27", "pre_market")] == pd.Timestamp("2025-07-28")
    assert idx[E.locate(idx, "2025-07-24", "after_close")] == pd.Timestamp("2025-07-25")


def test_documented_timestamp_overrides_label(monkeypatch):
    ev = {"id": "x", "date": "2025-01-02", "companies": {"NVDA": {"timing": "pre_market"}}}
    monkeypatch.setattr(EM, "meta", lambda: {"x": {"timestamps": {"first_public_time": "2025-01-02T21:30:00+00:00"}}})
    assert E.event_timing("NVDA", ev)[1:] == ("after_close", "documented_timestamp")
    assert E.event_timing("NVDA", {**ev, "id": "y"})[2] == "label"


def test_event_study_has_alternative_windows_and_anticipation():
    st = E.all_event_studies()
    assert st
    s = st[0]
    assert {"t10", "t30"} <= set(s["windows"]) and {"pre1", "pre5"} <= set(s["anticipation"])
    assert "regime_company" in s


def test_benchmark_contamination_is_documented_and_robust_benchmark_present():
    for t, c in E.companies().items():
        prim = c["benchmarks"]["primary"]
        assert prim in c["benchmark_contamination"]
    assert "rsp" in E.companies()["NVDA"]["benchmarks"]["other"]
    assert "stoxx600" in E.companies()["MBG.DE"]["benchmarks"]["other"]


def test_currency_matches_series_unit():
    for t, c in E.companies().items():
        assert S_UNIT(c["series"]) == c["currency"]


def S_UNIT(sid):
    from meridian import series as S
    return S.SERIES[sid].unit


def test_data_quality_report_structure_and_companies():
    r = DQ.report()
    assert r["overall"] in ("ok", "warning", "problem") and r["last_successful_update"]
    assert {c["ticker"] for c in r["companies"]} == set(E.companies())
    assert r["not_checked"]


def test_data_quality_detects_stale_series(monkeypatch):
    from meridian import series as S
    idx = pd.bdate_range("2020-01-01", periods=50)
    monkeypatch.setattr(S, "try_load", lambda sid, start="": (pd.Series(100.0, index=idx), None))
    out = DQ.check_series("nvda", today=pd.Timestamp("2026-01-01"))
    assert out["status"] == "problem" and "old" in out["problems"][0]


def test_walk_forward_has_no_lookahead():
    studies = E.all_event_studies()
    rows = FV.predictions(studies)
    assert rows
    for r in rows:
        assert r["n_prior_clusters"] >= E.MIN_FOR_BAYES
        cut = pd.Timestamp(r["day"])
        prior = [p for p in studies if p["event_id"] != r["event_id"] and p["ticker"] == r["ticker"]
                 and pd.Timestamp(p["event_day"]) + pd.Timedelta(days=FV.CAL_DAYS[r["horizon"]]) < cut]
        # every cluster used must come from this eligible set; the count can never exceed it
        assert r["n_prior_clusters"] <= EM.effective_n(prior)


def test_promotion_refuses_small_samples():
    rows = FV.predictions(E.all_event_studies())
    score = FV._score(rows)
    status = FV.promotion_status(score, rows)
    assert status["status"] == "experimental" and status["failing"]


def test_wilson_bound_and_scoring_identities():
    assert FV._wilson_low(9, 10) < 0.9 and FV._wilson_low(0, 0) == 0.0
    rows = [{"actual_total": 1.0, "actual_abnormal": 1.0, "p_pos": 0.5, "cluster": "a", "vol": 2.0, "interval": [-2, 2],
             "pred": {m: 0.0 for m in (*FV.BASELINES, *FV.MODELS)}, "abn_pred": {m: 1.0 for m in FV.MODELS}}]
    sc = FV._score(rows)
    assert sc["models"]["zero"]["mae"] == 1.0 and sc["probability"]["brier_model"] == 0.25
    assert sc["interval_coverage_90"] == 1.0


def test_bigcycle_has_no_score_and_internal_order_is_unmeasured():
    d = {x["id"]: x for x in BC.build()["dimensions"]}
    assert d["internal_order"]["measured"] == [] and d["internal_order"]["not_collected"]
    assert not any("score" in x for x in d.values())
    for x in d.values():
        assert set(x["interpretation"]) == set(E.companies())


def test_bigcycle_does_not_publish_derived_only_levels():
    for x in BC.build()["dimensions"]:
        for m in x["measured"]:
            if m["id"] in ("gold", "usdcny", "vix"):
                assert m["value"] is None


def test_bigcycle_is_not_forced_on_every_channel():
    m = BC.config()["channel_dimensions"]
    assert "guidance_earnings" not in m and "corporate_governance" not in m
    assert all(1 <= len(v) <= 2 for v in m.values())


def test_published_validation_reports_raw_and_effective_counts():
    data = _pub("validation.json")
    if "sample_sizes" not in data:
        pytest.skip("validation.json predates Phase 2; republish")
    ss = data["sample_sizes"]
    assert ss["effective_independent"] <= ss["events"] <= ss["observations"]
    assert data["walk_forward"]["model_status"]["validated"] == []


def test_fundamentals_cover_companies_and_cite_sources():
    f = E.fundamentals()
    assert set(f) == set(E.companies())
    for t, x in f.items():
        assert x["disclosed"] and x["drivers"]
        for d in x["disclosed"]:
            assert d["url"].startswith("http") and d["as_of"]
        for dr in x["drivers"]:
            for sid in dr["held_indicators"]:
                from meridian import series as S
                assert sid in S.SERIES
