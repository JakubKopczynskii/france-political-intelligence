"""Next-news engine, prediction ledger and outcome verification.

Every story below is a SYNTHETIC test fixture. Nothing here is real news and nothing here is real performance.
"""
import json
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

from meridian import equity as E
from meridian import ledger as L
from meridian import newsclass as NC
from meridian import newsseq as N
from meridian import nextnews as NN
from meridian import outcomes as OC
from meridian import prediction_eval as PE
from meridian.paths import PUBLIC_DATA_DIR

T0 = datetime(2027, 1, 10, 9, 0, tzinfo=timezone.utc)


def synthetic_story(sid, title, ticker, channels, published, score=70, official=False, also=0):
    """SYNTHETIC fixture shaped like a coverage story."""
    rel = [{"ticker": ticker, "score": 0.9, "mentioned": True, "channels": channels, "reasons": []}]
    imp = {"score": score, "parts": [], "not_assessed": []}
    raw = {"source_kind": "official" if official else "publisher", "also_reported_by": [{}] * also, "title": title, "summary": ""}
    cls = NC.classify(title, raw, rel, imp)
    return {"id": sid, "title": title, "url": f"https://example.invalid/{sid}", "publisher": "Synthetic Wire", "source_kind": raw["source_kind"],
            "published_at": published.isoformat(timespec="seconds"), "relevance": rel, "importance": imp, "classification": cls,
            "verification": {"also_reported_by": raw["also_reported_by"]}, "available_at": published.isoformat(timespec="seconds"), "analogues": [],
            "ai_summary": None}


@pytest.fixture
def ledger(tmp_path):
    return L.Ledger(tmp_path / "ledger.jsonl")


@pytest.fixture(scope="module")
def baselines():
    return {t: E.baseline(t) for t in E.companies()}


@pytest.fixture(scope="module")
def studies():
    return E.all_event_studies()


# ---------------------------------------------------------------- taxonomy and sequences

def test_taxonomy_is_valid_and_covers_every_catalogue_event():
    assert N.validate() == []
    assert all(o["category"] for o in N.observations())


def test_category_rules():
    assert N.category_of("export_controls", "adverse") == "export_control_tightening"
    assert N.category_of("tariffs", "favourable") == "tariff_relief"
    assert N.category_of("antitrust_regulation", "mixed") == "regulatory_ruling"
    assert N.category_of("rates_valuation", "adverse") is None


def test_sequences_keep_data_quality_status_and_order():
    seqs = N.sequences()
    assert seqs
    for s in seqs:
        assert s["data_quality"]["status"] == "catalogue_selected"
        dates = [x["date"] for x in s["steps"]]
        assert dates == sorted(dates)
        assert s["steps"][0]["gap_days"] is None


def test_duplicate_observations_do_not_inflate_triggers():
    trig = N._triggers("NVDA", "export_control_tightening", None, False)
    assert len({o["cluster"] for o in trig}) == len(trig)


# ---------------------------------------------------------------- estimates

def test_estimate_probability_bounds_and_grades():
    for w in (7, 30, 90, 180):
        r = N.estimate("MBG.DE", "guidance_cut", w, "guidance_cut", None, False)
        assert 0 < r["probability"] < 1 and r["interval_90"][0] <= r["probability"] <= r["interval_90"][1]
    assert N.estimate("NVDA", "export_control_tightening", 90, "export_control_tightening", None, False)["grade"] == "insufficient"


def test_no_lookahead_in_estimate():
    early = pd.Timestamp("2019-01-01")
    r = N.estimate("MBG.DE", "guidance_cut", 180, "guidance_cut", None, False, as_of=early)
    assert r["n_triggers"] <= 2          # only the 2018 profit warnings existed
    assert r["n_events_in_window"] <= r["n_triggers"]


def test_censoring_not_counted_as_miss():
    # as of a date just after a trigger, its window is not closed: it must be censored, not a "no"
    t = N._triggers("MBG.DE", "guidance_cut", None, False)[-1]
    r = N.estimate("MBG.DE", "guidance_cut", 180, "guidance_cut", None, False, as_of=t["date"] + pd.Timedelta(days=10))
    assert r["n_informative"] < r["n_triggers"]


def test_km_matches_hand_calculation():
    # 4 triggers: events at day 10 and 40, censored at 100 and 200. S(30)=0.75, S(60)=0.75*(1-1/3)=0.5
    times, events = [10, 40, 100, 200], [1, 1, 0, 0]
    assert N.km_survival(times, events, 30) == pytest.approx(0.75)
    assert N.km_survival(times, events, 60) == pytest.approx(0.5)


def test_first_event_distribution_is_mece():
    d = N.first_event_distribution("MBG.DE", "guidance_cut", None, 90, False)
    assert d and sum(d["probabilities"].values()) == pytest.approx(1.0)
    assert "none_catalogued" in d["probabilities"]


def test_rounding_never_claims_false_precision():
    for p in (0.0123, 0.4242, 0.9999):
        r = N.round_probability(p)
        assert 0.05 <= r <= 0.95 and abs(r / 0.05 - round(r / 0.05)) < 1e-9


# ---------------------------------------------------------------- classification

def test_sentiment_and_financial_direction_can_diverge():
    s = synthetic_story("S1", "Nvidia posts record growth but Commerce restricts chip exports", "NVDA", ["export_controls"], T0)
    c = s["classification"]["companies"][0]
    assert s["classification"]["linguistic_sentiment"]["label"] in ("mixed", "positive", "negative")
    assert c["financial_direction"] in ("bearish", "uncertain")
    assert s["classification"]["market_surprise"]["status"] == "not_assessed"


def test_relief_words_reverse_direction_for_tariffs():
    adv = synthetic_story("S2", "US imposes new tariffs on EU cars", "MBG.DE", ["tariffs"], T0)
    fav = synthetic_story("S3", "US delays tariffs on EU cars", "MBG.DE", ["tariffs"], T0)
    assert adv["classification"]["companies"][0]["story_direction"] == "adverse"
    assert fav["classification"]["companies"][0]["story_direction"] == "favourable"


def test_investment_story_has_conflicting_effects():
    s = synthetic_story("S4", "Mercedes-Benz announces capital expenditure for new plant and warns on margins", "MBG.DE", ["guidance_earnings"], T0)
    assert s["classification"]["companies"][0]["conflicting_effects"]


def test_novelty_marks_repeats():
    a = synthetic_story("A", "Mercedes-Benz cuts profit outlook on China weakness", "MBG.DE", ["guidance_earnings"], T0)
    b = synthetic_story("B", "Mercedes-Benz cuts profit outlook on China weakness again", "MBG.DE", ["guidance_earnings"], T0 + timedelta(hours=3))
    NC.annotate_novelty([a, b])
    assert a["classification"]["novelty"]["status"] == "new" and b["classification"]["novelty"]["status"] == "repeat"


# ---------------------------------------------------------------- ledger: creation, immutability

def test_prediction_created_with_required_fields(ledger, baselines, studies):
    s = synthetic_story("SYN-1", "Mercedes-Benz cuts full-year profit outlook, warns on tariffs", "MBG.DE", ["guidance_earnings", "tariffs"], T0)
    res = NN.generate([s], studies, baselines, ledger, T0)
    assert res["created"] > 0
    for p in ledger.predictions().values():
        for k in L.REQUIRED_PREDICTION:
            assert p.get(k) not in (None, "", [], {})
        assert p["model_version"] == NN.MODEL_VERSION and p["target_type"] == "reported_development"
        assert p["occurrence_probability"] == {"status": "not_estimated"}
        assert p["probability"] is None or 0 < p["probability"] < 1
        assert p["forecast_start"] < p["forecast_expiry"]
    assert ledger.verify() == []


def test_rerun_is_idempotent(ledger, baselines, studies):
    s = synthetic_story("SYN-1", "Mercedes-Benz cuts full-year profit outlook, warns on tariffs", "MBG.DE", ["guidance_earnings", "tariffs"], T0)
    NN.generate([s], studies, baselines, ledger, T0)
    n = len(ledger.rows())
    again = NN.generate([s], studies, baselines, ledger, T0 + timedelta(hours=6))
    assert again["created"] == 0 and len(ledger.rows()) == n


def test_original_probability_survives_updates(ledger, baselines, studies):
    s = synthetic_story("SYN-1", "Mercedes-Benz cuts full-year profit outlook, warns on tariffs", "MBG.DE", ["guidance_earnings", "tariffs"], T0)
    NN.generate([s], studies, baselines, ledger, T0)
    pid, p = next((k, v) for k, v in ledger.predictions().items() if v["target"] != "scenario_set")
    before = json.dumps(ledger.predictions()[pid], sort_keys=True)
    ledger.add_update(pid, 0.5, None, "New evidence in synthetic test", [{"kind": "synthetic"}], NN.MODEL_VERSION, T0 + timedelta(days=1))
    assert json.dumps(ledger.predictions()[pid], sort_keys=True) == before
    assert ledger.latest_probability(pid)["probability"] == 0.5 and ledger.predictions()[pid]["probability"] == p["probability"]
    assert ledger.verify() == []


def test_tampering_is_detected(ledger, baselines, studies):
    s = synthetic_story("SYN-1", "Mercedes-Benz cuts full-year profit outlook, warns on tariffs", "MBG.DE", ["guidance_earnings", "tariffs"], T0)
    NN.generate([s], studies, baselines, ledger, T0)
    rows = ledger.rows()
    i = next(i for i, r in enumerate(rows) if r["type"] == "prediction" and r["probability"])
    text = ledger.path.read_text(encoding="utf-8").splitlines()
    rows[i]["probability"] = 0.95
    text[i] = json.dumps(rows[i], ensure_ascii=False, sort_keys=True)
    ledger.path.write_text("\n".join(text) + "\n", encoding="utf-8")
    assert any("hash mismatch" in e for e in ledger.verify())


def test_removed_line_breaks_chain(ledger, baselines, studies):
    s = synthetic_story("SYN-1", "Mercedes-Benz cuts full-year profit outlook, warns on tariffs", "MBG.DE", ["guidance_earnings", "tariffs"], T0)
    NN.generate([s], studies, baselines, ledger, T0)
    lines = ledger.path.read_text(encoding="utf-8").splitlines()
    ledger.path.write_text("\n".join(lines[:1] + lines[2:]) + "\n", encoding="utf-8")
    assert ledger.verify()


def test_model_version_cannot_be_silently_changed(ledger):
    ledger.register_model("m", "v1", {"a": 1}, "x", T0)
    assert ledger.register_model("m", "v1", {"a": 1}, "x", T0)["config_hash"]
    with pytest.raises(L.LedgerError):
        ledger.register_model("m", "v1", {"a": 2}, "x", T0)


def test_invalid_predictions_rejected(ledger):
    NN.register(ledger, T0)
    base = dict(prediction_id="NP-x", company="NVDA", trigger_id="t", target="x", target_definition="d", horizon="30d",
                forecast_start="2027-01-01T00:00:00+00:00", forecast_expiry="2027-02-01T00:00:00+00:00", evidence=[{"a": 1}],
                model_name=NN.MODEL_NAME, model_version=NN.MODEL_VERSION, model_config_hash=L.config_hash(NN.CONFIG), explanation="e",
                grades={"c": 1}, reference_class={"n": 1}, probability=0.3)
    for bad in ({"probability": 1.2}, {"probability": 0.0}, {"forecast_expiry": "2026-01-01T00:00:00+00:00"}, {"model_version": "nope"}, {"model_config_hash": "bad"}):
        with pytest.raises(L.LedgerError):
            ledger.add_prediction({**base, **bad}, T0)
    assert ledger.add_prediction(base, T0)["type"] == "prediction"


def test_scenario_distribution_must_sum_to_one(ledger):
    with pytest.raises(L.LedgerError):
        L.Ledger._check_prob(None, {"a": 0.5, "b": 0.4}, None)
    L.Ledger._check_prob(None, {"a": 0.5, "b": 0.5}, None)


def test_as_of_reconstructs_the_original_forecast(ledger, baselines, studies):
    s = synthetic_story("SYN-1", "Mercedes-Benz cuts full-year profit outlook, warns on tariffs", "MBG.DE", ["guidance_earnings", "tariffs"], T0)
    NN.generate([s], studies, baselines, ledger, T0)
    pid = next(k for k, v in ledger.predictions().items() if v["target"] != "scenario_set")
    ledger.add_update(pid, 0.6, None, "synthetic", [{"kind": "synthetic"}], NN.MODEL_VERSION, T0 + timedelta(days=2))
    then = ledger.as_of((T0 + timedelta(days=1)).isoformat(timespec="seconds"))
    assert not any(r["type"] == "update" for r in then) and any(r["type"] == "prediction" for r in then)


# ---------------------------------------------------------------- end to end (the acceptance test)

def test_end_to_end_prediction_outcome_and_score_without_touching_original(ledger, baselines, studies):
    """SYNTHETIC: predict from a story, ingest a later synthetic story, evaluate, score. The original forecast must not change."""
    trigger = synthetic_story("SYN-TRIG", "Mercedes-Benz cuts full-year profit outlook, warns on tariffs", "MBG.DE", ["guidance_earnings", "tariffs"], T0)
    NN.generate([trigger], studies, baselines, ledger, T0)
    preds = {k: v for k, v in ledger.predictions().items() if v["target"] != "scenario_set"}
    assert preds, "the guidance-cut trigger has enough precedents to produce forecasts"
    pid, p = next(iter(preds.items()))
    original = json.dumps(p, sort_keys=True)
    assert p["target"] in N.categories()
    # a later synthetic development of exactly the predicted category, reported by two publishers
    cat = p["target"]
    rule = next(r for r in N.taxonomy()["rules"] if r["category"] == cat)
    mech = rule["mechanism"][0] if isinstance(rule["mechanism"], list) else rule["mechanism"]
    direction = rule.get("direction")
    direction = direction[0] if isinstance(direction, list) else direction
    word = {"adverse": "cuts", "favourable": "raises"}.get(direction, "updates")
    later = synthetic_story("SYN-LATER", f"Mercedes-Benz {word} guidance and policy on {mech.replace('_', ' ')}", "MBG.DE", [mech], T0 + timedelta(days=3), also=1)
    later["classification"]["companies"][0]["category"] = cat       # fixture: pin the classification to the predicted category
    res = OC.evaluate(ledger, [later], T0 + timedelta(days=4))
    assert res["evaluated"] >= 1
    st = ledger.latest_status(pid)
    assert st["status"] == "occurred" and st["record"]["evidence"][0]["story_id"] == "SYN-LATER"
    assert json.dumps(ledger.predictions()[pid], sort_keys=True) == original        # original untouched
    tr = PE.track_record(ledger)
    assert tr["scored_binary"] >= 1 and tr["label"] == "insufficient_data"          # one trigger: no claim
    row = next(r for r in tr["predictions"] if r["prediction_id"] == pid)
    assert row["original_probability"] == p["probability"] and row["status"] == "occurred"
    assert ledger.verify() == []


# ---------------------------------------------------------------- outcome rules

def _one_prediction(ledger, baselines, studies):
    s = synthetic_story("SYN-1", "Mercedes-Benz cuts full-year profit outlook, warns on tariffs", "MBG.DE", ["guidance_earnings", "tariffs"], T0)
    NN.generate([s], studies, baselines, ledger, T0)
    pid = next(k for k, v in ledger.predictions().items() if v["target"] != "scenario_set")
    return pid, ledger.predictions()[pid]


def test_single_publisher_match_is_inconclusive_not_confirmed(ledger, baselines, studies):
    pid, p = _one_prediction(ledger, baselines, studies)
    later = synthetic_story("SYN-L", "Something unrelated happened", "MBG.DE", ["guidance_earnings"], T0 + timedelta(days=2), also=0)
    later["classification"]["companies"][0]["category"] = p["target"]
    OC.evaluate(ledger, [later], T0 + timedelta(days=3))
    st = ledger.latest_status(pid)
    assert st["status"] == "inconclusive" and st["record"]["extra"]["needs_review"]


def test_duplicate_of_trigger_is_not_an_outcome(ledger, baselines, studies):
    pid, p = _one_prediction(ledger, baselines, studies)
    dup = synthetic_story("SYN-D", "Mercedes-Benz cuts full-year profit outlook, warns on tariffs", "MBG.DE", ["guidance_earnings"], T0 + timedelta(days=1), also=2)
    dup["classification"]["companies"][0]["category"] = p["target"]
    OC.evaluate(ledger, [dup], T0 + timedelta(days=2))
    assert ledger.latest_status(pid)["status"] == "pending"


def test_expiry_without_match_is_not_proof_and_scoring_needs_coverage(ledger, baselines, studies):
    pid, p = _one_prediction(ledger, baselines, studies)
    after = T0 + timedelta(days=p["window_days"] + 2)
    OC.evaluate(ledger, [], after)
    st = ledger.latest_status(pid)
    assert st["status"] == "not_observed_by_expiry"
    assert st["record"]["extra"]["scorable"] is False          # no heartbeats were recorded: absence is not evidence
    assert "does not prove" in st["record"]["notes"]
    assert PE.track_record(ledger)["scored_binary"] == 0


def test_absence_scored_only_with_adequate_coverage(ledger, baselines, studies):
    pid, p = _one_prediction(ledger, baselines, studies)
    for d in range(p["window_days"]):
        ledger.add_heartbeat((T0 + timedelta(days=d)).date().isoformat(), {"MBG.DE": 3}, 9, 10, T0 + timedelta(days=d))
    OC.evaluate(ledger, [], T0 + timedelta(days=p["window_days"] + 2))
    rec = ledger.latest_status(pid)["record"]
    cat_assessable = N.categories().get(p["target"], {}).get("absence_assessable", False)
    assert rec["coverage"]["adequate"] is True and rec["extra"]["scorable"] is cat_assessable


def test_not_observed_before_expiry_stays_pending(ledger, baselines, studies):
    pid, p = _one_prediction(ledger, baselines, studies)
    OC.evaluate(ledger, [], T0 + timedelta(days=1))
    assert ledger.latest_status(pid)["status"] == "pending"


def test_evaluation_failure_does_not_touch_forecasts(ledger, baselines, studies):
    pid, p = _one_prediction(ledger, baselines, studies)
    before = ledger.path.read_text(encoding="utf-8")
    with pytest.raises(Exception):
        OC.evaluate(ledger, [{"id": "broken"}], T0 + timedelta(days=2))
    assert ledger.path.read_text(encoding="utf-8").startswith(before)


def test_review_requires_reviewer_and_reason(ledger, baselines, studies):
    pid, _ = _one_prediction(ledger, baselines, studies)
    with pytest.raises(L.LedgerError):
        ledger.add_review(pid, "cancelled_or_invalidated", "", "x")
    ledger.add_review(pid, "cancelled_or_invalidated", "reviewer-1", "trigger story retracted", [])
    assert ledger.latest_status(pid)["status"] == "cancelled_or_invalidated"


# ---------------------------------------------------------------- scoring

def test_scoring_rules_match_hand_calculation():
    p, y = np.array([0.8, 0.2]), np.array([1.0, 0.0])
    assert PE.brier(p, y) == pytest.approx(0.04)
    assert PE.log_loss(p, y) == pytest.approx(-np.log(0.8))
    assert PE.multiclass_brier({"a": 0.5, "b": 0.5}, "a") == pytest.approx(0.5)
    assert PE.multiclass_log_loss({"a": 0.5, "b": 0.5}, "b") == pytest.approx(np.log(2))


def test_labels_refuse_claims_on_small_samples():
    assert PE.label_for(5) == "insufficient_data" and PE.label_for(50) == "provisional" and PE.label_for(150) == "evaluated"
    assert PE.cluster_bootstrap({"a": [0.1], "b": [0.2]}) is None


def test_backtest_is_chronological_and_labelled_not_live():
    b = PE.backtest()
    assert b["status"] == "run" and b["label"] == "insufficient_data"
    assert any("Not live performance" in x for x in b["limitations"])
    assert b["promotion"]["status"] == "experimental"
    assert b["independent_trigger_clusters"] <= len({o["cluster"] for o in N.observations()})


# ---------------------------------------------------------------- market impact stays separate

def test_market_impact_is_separate_and_gives_no_price_target(studies, baselines):
    out = NN.market_impact("MBG.DE", "guidance_cut", studies, 1.5)
    assert out["no_price_target"] and "not combined" in out["separate_from_occurrence"]
    if out["status"] == "experimental":
        assert out["p_positive"] + out["p_negative"] + out["p_neutral"] == pytest.approx(1.0, abs=0.02)
    insufficient = NN.market_impact("NVDA", "export_control_tightening", studies, 1.5)
    assert insufficient["status"] == "insufficient"


def test_no_estimate_when_history_is_thin(ledger, baselines, studies):
    s = synthetic_story("SYN-X", "Commerce restricts Nvidia chip exports to China", "NVDA", ["export_controls"], T0)
    res = NN.generate([s], studies, baselines, ledger, T0)
    e = next(e for e in res["entries"] if e["ticker"] == "NVDA")
    assert e["status"] == "no_reliable_estimate" and "independent" in e["reason"]
    assert not ledger.predictions()


# ---------------------------------------------------------------- published data

def _pub(name):
    p = PUBLIC_DATA_DIR / "coverage" / name
    if not p.exists():
        pytest.skip(f"{name} not built")
    return json.loads(p.read_text(encoding="utf-8"))


def test_published_next_news_has_integrity_and_no_validated_claim():
    d = _pub("next_news.json")
    if "track_record" not in d:
        pytest.skip("older build")
    assert d["ledger_problems"] == []
    assert d["backtest"]["promotion"]["status"] == "experimental"
    assert d["track_record"]["label"] in ("insufficient_data", "provisional", "evaluated")


def test_published_predictions_match_ledger_chain():
    d = _pub("predictions.json")
    if "ledger" not in d:
        pytest.skip("older build")
    assert d["ledger"]["problems"] == []


# ---------------------------------------------------------------- company brief (synthetic items)

def _item(i, direction, novelty="new", conf="high", imp=80, rel=1.0, sent="neutral"):
    return {"id": f"S{i}", "title": f"Synthetic {i}", "financial_direction": direction, "novelty": novelty, "classification_confidence": conf,
            "importance": imp, "relevance": rel, "sentiment": sent}


def test_tilt_needs_enough_stories():
    t = NC.tilt([_item(1, "bullish"), _item(2, "bullish")])
    assert t["label"] == "insufficient_evidence"


def test_tilt_repeats_cannot_dominate():
    items = [_item(1, "bearish"), _item(2, "bullish"), _item(3, "bullish")] + [_item(10 + i, "bearish", novelty="repeat") for i in range(20)]
    t = NC.tilt(items)
    assert t["stories_counted"] == 3 and t["weight_by_direction"]["bearish"] == pytest.approx(t["weight_by_direction"]["bullish"] / 2)
    assert t["label"] in ("bullish", "mixed")


def test_tilt_mixed_and_uncertain():
    assert NC.tilt([_item(1, "bullish"), _item(2, "bearish"), _item(3, "bullish"), _item(4, "bearish")])["label"] == "mixed"
    assert NC.tilt([_item(1, "uncertain"), _item(2, "uncertain"), _item(3, "bullish")])["label"] == "uncertain"
    assert NC.tilt([_item(1, "bearish"), _item(2, "bearish"), _item(3, "bearish")])["label"] == "bearish"


def test_tone_and_tilt_are_independent():
    items = [_item(i, "bullish", sent="negative") for i in range(4)]
    assert NC.tone(items)["label"] == "negative" and NC.tilt(items)["label"] == "bullish"


def test_published_briefs_are_complete():
    d = _pub("next_news.json")
    if "briefs" not in d:
        pytest.skip("older build")
    assert set(d["briefs"]) == {"NVDA", "AAPL", "MBG.DE"}
    for b in d["briefs"].values():
        assert b["summary"] and b["why"] and len(b["top3"]) <= 3
        assert all(r["novelty"] != "repeat" for r in b["top3"])
        assert b["financial_tilt"]["label"] and b["tone"]["label"]


def test_every_story_has_a_forecast_or_a_stated_reason():
    d = _pub("stories.json")
    for s in d["stories"]:
        if "classification" not in s:
            pytest.skip("older build")
        has = any(e["status"] == "estimated" for e in s.get("next_news", [])) or any(e["status"] != "estimated" and e["reason"] for e in s.get("next_news", []))
        assert has or s.get("next_news_skipped", {}).get("text"), s["id"]
