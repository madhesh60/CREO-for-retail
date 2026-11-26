"""Copy suggestions, auto-fix and the live compliance score."""

from copy_engine import compliance_score, suggest_fixes, suggest_headlines
from validator import validate_text_content


def test_every_suggested_headline_is_compliant():
    for category in ("alcohol", "beverage", "food", "personal_care"):
        result = suggest_headlines(category)
        assert result["suggestions"], category
        for pair in result["suggestions"]:
            assert validate_text_content(pair["headline"], pair["subhead"], "")["valid"]


def test_suggest_fixes_rewrites_banned_terms():
    fix = suggest_fixes("Best taste, win a prize, 50% off")
    assert fix["rewritten"] != fix["original"]
    assert any(c["term"] == "best" and c["replacement"] == "great" for c in fix["changes"])
    assert "50%" not in fix["rewritten"]
    assert fix["compliant"]


def test_compliance_score_clean_and_blocked():
    clean = compliance_score(
        {"main_message": "Taste The Bold", "sub_message": "Flavour that shows up"}
    )
    assert clean["score"] == 100 and clean["status"] == "safe" and clean["errors"] == []

    bad = compliance_score({"main_message": "WIN a prize*", "sub_message": "50% off eco deal"})
    assert bad["status"] == "blocked" and bad["score"] < 100
    assert "headline" in bad["fixes"] and "subhead" in bad["fixes"]


def test_compliance_score_deduplicates_structure_errors():
    res = compliance_score({"main_message": "", "sub_message": ""})
    headline_errors = [e for e in res["errors"] if "Headline is mandatory" in e]
    assert len(headline_errors) == 1
