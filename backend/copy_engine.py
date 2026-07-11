"""
copy_engine.py — Compliant copy suggestion + live compliance scoring
====================================================================

Two small, dependency-free helpers used by the new API endpoints:

  * suggest_headlines(category, mood)  -> compliant headline/subhead ideas
  * compliance_score(spec)             -> live 0-100 score + per-field issues

Both are guaranteed safe: every generated headline is passed back through the
real `validate_text_content` validator, so nothing that violates a Tesco copy
rule is ever suggested.
"""

from validator import validate_text_content, validate_spec


# Curated, compliance-safe copy pools. Deliberately avoid every banned term
# (no prices, no "win/eco/charity/best/save", no asterisks). Each is still
# validated before being returned, so the pool can be edited freely.
_HEADLINES = {
    "warm":    ["Made For Cosy Moments", "Bring The Warmth Home", "Comfort In Every Bite", "Rich, Warm & Inviting"],
    "fresh":   ["Freshness You Can Taste", "Naturally Good", "Crisp & Full Of Life", "Fresh Picks For You"],
    "cool":    ["Cool, Calm & Refreshing", "Chill Out With Us", "Refresh Your Day", "Smooth & Refreshing"],
    "premium": ["Crafted With Care", "The Finer Choice", "Elevate Every Moment", "Quality You Can Feel"],
    "natural": ["Simply Wholesome", "Rooted In Goodness", "Honest & Natural", "Real Ingredients, Real Taste"],
    "bold":    ["Taste The Bold", "Make It Count", "Big On Flavour", "Bring The Energy"],
    "minimal": ["Beautifully Simple", "Less, But Better", "Pure & Uncomplicated", "The Essentials, Done Right"],
}

_SUBHEADS = {
    "warm":    ["Perfect for sharing", "A little comfort every day", "Warmth in every moment"],
    "fresh":   ["Picked at its best", "Goodness in every serving", "Freshly made for you"],
    "cool":    ["Keep it cool and easy", "Your everyday refresh", "Light and revitalising"],
    "premium": ["Thoughtfully made", "For the moments that matter", "Attention in every detail"],
    "natural": ["Nothing you can't pronounce", "Made the honest way", "Grown with care"],
    "bold":    ["Flavour that shows up", "Turn it up a notch", "For the bold at heart"],
    "minimal": ["Everything you need", "Clean and considered", "Quietly excellent"],
}

# Category flavour appended for a bit of relevance without risking a banned term.
_CATEGORY_HINT = {
    "alcohol": "premium",
    "beverage": "cool",
    "food": "warm",
    "personal_care": "fresh",
}


def suggest_headlines(category="food", mood=None, n=4):
    """
    Return up to `n` compliance-verified headline+subhead pairs for the given
    product category / colour mood. Every pair passes `validate_text_content`.
    """
    mood = (mood or _CATEGORY_HINT.get(category, "warm")).lower()
    heads = _HEADLINES.get(mood, _HEADLINES["warm"])
    subs = _SUBHEADS.get(mood, _SUBHEADS["warm"])

    suggestions = []
    for i, head in enumerate(heads):
        sub = subs[i % len(subs)]
        result = validate_text_content(head, sub, "")
        if result["valid"]:                       # only surface fully-compliant copy
            suggestions.append({"headline": head, "subhead": sub})
        if len(suggestions) >= n:
            break
    return {"mood": mood, "category": category, "suggestions": suggestions}


def compliance_score(spec):
    """
    Compute a live 0-100 compliance score for a spec-in-progress, without doing
    any image work. Combines structural checks (`validate_spec`) and copy checks
    (`validate_text_content`). Returns score, status colour, and the issue list.
    """
    struct_errors = validate_spec(spec) or []
    text_res = validate_text_content(
        spec.get("main_message") or "",
        spec.get("sub_message") or "",
        spec.get("cta_text") or "",
    )
    all_errors = list(struct_errors) + list(text_res.get("errors", []))
    warnings = list(text_res.get("warnings", []))

    # Each hard error costs 20 points, each warning 5, floored at 0.
    score = max(0, 100 - 20 * len(all_errors) - 5 * len(warnings))
    if all_errors:
        status = "blocked"      # red — cannot export
    elif warnings:
        status = "warning"      # amber — needs confirmation
    else:
        status = "safe"         # green — good to go

    return {
        "score": score,
        "status": status,
        "errors": all_errors,
        "warnings": warnings,
        "blocking": len(all_errors),
    }
