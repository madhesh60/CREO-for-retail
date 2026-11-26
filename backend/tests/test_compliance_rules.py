"""Copy-rule matchers: word boundaries, safe compounds, price call-outs, alcohol keywords."""

import pytest

import compliance_rules as rules


@pytest.mark.parametrize(
    "text",
    [
        "Sugar free and tasty",
        "Green tea for calm mornings",
        "Evergreen flavour",
        "Ginger and lime",
        "Apple crumble",
        "Twin pack for sharing",
        "Discover our range",
        "Kick off the weekend",
        "Fresh winter warmers",
        "Offers a smooth finish",
        "Special edition",
        "Gluten-free goodness",
    ],
)
def test_everyday_copy_is_not_blocked(text):
    assert rules.find_forbidden_terms(text) == []
    assert rules.find_price_callouts(text) == []


@pytest.mark.parametrize(
    "text, expected_category",
    [
        ("Win a prize today", "competitions"),
        ("Enter our draw", "competitions"),
        ("Best served chilled", "claims"),
        ("Voted number one", "claims"),
        ("Our greener planet", "sustainability"),
        ("Sustainably sourced", "sustainability"),
        ("Eco packaging", "sustainability"),
        ("Supporting local farmers", "charity"),
        ("In partnership with Food Bank", "charity"),
        ("Money back guarantee", "financial"),
        ("Terms apply", "tcs"),
        ("T&Cs apply", "tcs"),
        ("Exclusive at Tesco", "tesco_bad_tags"),
    ],
)
def test_banned_copy_is_detected(text, expected_category):
    hits = rules.find_forbidden_terms(text)
    assert hits, f"expected a hit for {text!r}"
    assert any(h["category"] == expected_category for h in hits)


@pytest.mark.parametrize(
    "text",
    [
        "50% off this week",
        "Half price treats",
        "Only £2.50",
        "Save today",
        "Free gift inside",
        "Money off vouchers",
        "Buy one get one",
        "Limited time only",
        "Special offer inside",
        "20p off",
    ],
)
def test_price_callouts_detected(text):
    assert rules.find_price_callouts(text)


def test_suggestions_are_attached():
    hits = rules.find_forbidden_terms("Best in the world")
    best = next(h for h in hits if h["term"] == "best")
    assert best["suggestion"] == "great"


def test_alcohol_keywords_use_word_boundaries():
    assert rules.contains_alcohol_keyword("Gin and tonic")
    assert rules.contains_alcohol_keyword("Golden Lager Nights")
    assert not rules.contains_alcohol_keyword("Apple crumble")  # 'rum' inside a word
    assert not rules.contains_alcohol_keyword("Kale salad")  # 'ale' inside a word
    assert not rules.contains_alcohol_keyword("Sparkling water bottle")


def test_cta_allow_list():
    assert rules.is_allowed_cta("Learn more")
    assert rules.is_allowed_cta("view RANGE")
    assert rules.is_allowed_cta("")
    assert not rules.is_allowed_cta("Shop now")


def test_public_rules_is_json_safe():
    import json

    payload = rules.public_rules()
    json.dumps(payload)
    assert payload["tesco_tags"] == rules.TESCO_TAGS
    assert "E002" in payload["rule_sources"]
    assert payload["export_max_kb"] == 500
