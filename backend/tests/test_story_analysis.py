from services import story_analysis as sa
from services.rss_ingestion import apply_topic_tags, is_off_topic


def test_tags_match_whole_words_only():
    assert "politics" not in apply_topic_tags("La participation au marathon", "")
    assert "politics" in apply_topic_tags("Présidentielle 2027 : les partis s'organisent", "")


def test_sport_and_lifestyle_are_off_topic():
    assert is_off_topic("https://www.lemonde.fr/sport/article/x.html", "La défense de fer des Bleues")
    assert is_off_topic("https://example.org/a", "Miss France 2027 est couronnée")
    assert not is_off_topic("https://www.lemonde.fr/politique/article/x.html", "Le budget à l'Assemblée")


def test_model_answer_is_limited_to_closed_lists():
    out = sa.validate({"economic": True, "mechanisms": ["tariff_escalation", "made_up"],
                       "themes": ["us-tariffs-trade", "nope"],
                       "sectors": [{"sector": "Energy", "direction": "up"}, {"sector": "Crypto"}]})
    assert out["mechanisms"] == ["tariff_escalation"]
    assert out["themes"] == ["us-tariffs-trade"]
    assert out["sectors"] == [{"sector": "Energy", "direction": "unclear", "reason": ""}]


def test_non_economic_item_gets_nothing():
    out = sa.validate({"economic": False, "mechanisms": ["banking_panic"], "new_theme": "Pageants",
                       "sectors": [{"sector": "Energy"}]})
    assert (out["mechanisms"], out["sectors"], out["new_theme"]) == ([], [], "")


def test_history_needs_a_shared_primary_mechanism():
    assert sa.history_matches([]) == []
    assert sa.history_matches(["tariff_escalation"])[0]["slug"] == "smoot-hawley-1930"


def test_company_names_are_found_as_whole_words():
    assert [c["ticker"] for c in sa.named_companies("Airbus signe un contrat")] == ["AIR.PA"]
    assert sa.named_companies("une couleur orange") == []


def test_topics_match_whole_words_and_keep_short_capitals():
    assert [t["title"] for t in sa.match_topics("Présidentielle 2027 : Le Pen en tête")] == ["French presidential race"]
    assert sa.match_topics("Il dit que j'ai raison") == []
    assert sa.match_topics("The Federal Reserve holds rates")[0]["theme"] == "us-inflation-fed"


def test_background_cases_say_which_theme_they_come_from():
    out = sa.enrich("Federal Reserve issues FOMC statement", "", {"economic": True})
    assert out["history"] and all(h["via_theme"] and not h["shared"] for h in out["history"])


def test_keyword_rules_give_direct_history_and_undirected_sectors():
    out = sa.enrich("New tariffs hit French luxury exports", "", {"economic": True})
    assert any(h["shared"] for h in out["history"])
    assert [e["sector"] for e in out["exposure"]] == ["Consumer Discretionary"]
    assert out["exposure"][0]["direction"] == "unclear" and out["exposure"][0]["basis"] == "keyword"


def test_every_rule_names_a_real_mechanism_and_sector():
    assert set(sa.rules()["mechanisms"]) <= set(sa.research.mechanisms()["items"])
    assert {r["sector"] for r in sa.rules()["sectors"]} <= set(sa.SECTORS)
