"""
copy_engine.py - Compliant copy suggestions, auto-fix and live scoring.

  suggest_headlines(category, mood) -> headline/subhead pairs that pass validation
  suggest_fixes(text)               -> nearest compliant rewrite for banned terms
  compliance_score(spec)            -> live 0-100 score with structured issues

Every suggestion is passed back through the real validator before it is
returned, so nothing the engine proposes can violate a Tesco copy rule.
"""

from __future__ import annotations

import re

from compliance_rules import FORBIDDEN_TERM_SUGGESTIONS, find_forbidden_terms, find_price_callouts
from validator import validate_spec, validate_text_content

# Curated, compliance-safe copy pools grouped by colour mood.
_HEADLINES = {
    "warm": [
        "Made For Cosy Moments",
        "Bring The Warmth Home",
        "Comfort In Every Bite",
        "Rich, Warm & Inviting",
    ],
    "fresh": [
        "Freshness You Can Taste",
        "Naturally Good",
        "Crisp & Full Of Life",
        "Fresh Picks For You",
    ],
    "cool": [
        "Cool, Calm & Refreshing",
        "Chill Out With Us",
        "Refresh Your Day",
        "Smooth & Refreshing",
    ],
    "premium": [
        "Crafted With Care",
        "The Finer Choice",
        "Elevate Every Moment",
        "Quality You Can Feel",
    ],
    "natural": [
        "Simply Wholesome",
        "Rooted In Goodness",
        "Honest & Natural",
        "Real Ingredients, Real Taste",
    ],
    "bold": ["Taste The Bold", "Make It Count", "Big On Flavour", "Bring The Energy"],
    "minimal": [
        "Beautifully Simple",
        "Less, But Better",
        "Pure & Uncomplicated",
        "The Essentials, Done Right",
    ],
}

_SUBHEADS = {
    "warm": ["Perfect for sharing", "A little comfort every day", "Warmth in every moment"],
    "fresh": ["Picked at its peak", "Goodness in every serving", "Freshly made for you"],
    "cool": ["Keep it cool and easy", "Your everyday refresh", "Light and revitalising"],
    "premium": ["Thoughtfully made", "For the moments that matter", "Attention in every detail"],
    "natural": ["Nothing you can't pronounce", "Made the honest way", "Grown with care"],
    "bold": ["Flavour that shows up", "Turn it up a notch", "For the bold at heart"],
    "minimal": ["Everything you need", "Clean and considered", "Quietly excellent"],
}

_CATEGORY_HINT = {
    "alcohol": "premium",
    "beverage": "cool",
    "food": "warm",
    "personal_care": "fresh",
}


def suggest_headlines(category: str = "food", mood: str | None = None, n: int = 4) -> dict:
    """Up to `n` compliance-verified headline + subhead pairs for a category / mood."""
    mood = (mood or _CATEGORY_HINT.get(category, "warm")).lower()
    heads = _HEADLINES.get(mood, _HEADLINES["warm"])
    subs = _SUBHEADS.get(mood, _SUBHEADS["warm"])

    suggestions = []
    for i, head in enumerate(heads):
        sub = subs[i % len(subs)]
        if validate_text_content(head, sub, "")["valid"]:
            suggestions.append({"headline": head, "subhead": sub})
        if len(suggestions) >= n:
            break
    return {"mood": mood, "category": category, "suggestions": suggestions}


def suggest_fixes(text: str) -> dict:
    """
    Propose the nearest compliant rewrite for a piece of copy. Banned terms with a
    known alternative are swapped; price call-outs and unknown terms are removed.
    """
    original = text or ""
    rewritten = original
    changes = []

    for hit in find_forbidden_terms(original):
        replacement = hit.get("suggestion") or FORBIDDEN_TERM_SUGGESTIONS.get(hit["term"]) or ""
        pattern = re.compile(
            r"(?<![\w&])" + re.escape(hit["term"]).replace(r"\ ", r"\s+") + r"(?![\w&])", re.I
        )
        new_text = pattern.sub(replacement, rewritten)
        if new_text != rewritten:
            changes.append(
                {"term": hit["term"], "replacement": replacement or None, "reason": hit["label"]}
            )
            rewritten = new_text

    for fragment in find_price_callouts(rewritten):
        new_text = re.sub(re.escape(fragment), "", rewritten, flags=re.I)
        if new_text != rewritten:
            changes.append({"term": fragment, "replacement": None, "reason": "price call-out"})
            rewritten = new_text

    rewritten = re.sub(r"\s{2,}", " ", rewritten).strip(" ,.-")
    still_valid = validate_text_content(rewritten or "placeholder", "placeholder", "")["valid"]
    return {
        "original": original,
        "rewritten": rewritten,
        "changes": changes,
        "compliant": still_valid,
    }


def compliance_score(spec: dict) -> dict:
    """
    Live 0-100 compliance score for a spec-in-progress (no image work).
    Combines structural checks and per-field copy checks, de-duplicated.
    """
    struct_errors = validate_spec(spec) or []
    text_res = validate_text_content(
        spec.get("main_message") or "",
        spec.get("sub_message") or "",
        spec.get("cta_text") or "",
    )

    all_errors: list[str] = []
    for err in list(struct_errors) + list(text_res.get("errors", [])):
        if err not in all_errors:
            all_errors.append(err)
    warnings = list(text_res.get("warnings", []))

    score = max(0, 100 - 20 * len(all_errors) - 5 * len(warnings))
    status = "blocked" if all_errors else ("warning" if warnings else "safe")

    fixes = {}
    for field, key in (("headline", "main_message"), ("subhead", "sub_message")):
        value = spec.get(key) or ""
        if value and any(issue["field"] == field for issue in text_res.get("issues", [])):
            fixes[field] = suggest_fixes(value)

    return {
        "score": score,
        "status": status,
        "errors": all_errors,
        "warnings": warnings,
        "issues": text_res.get("issues", []),
        "fixes": fixes,
        "blocking": len(all_errors),
    }
