"""
compliance_rules.py - The single source of truth for retailer + brand rules.

Every rule in docs/compliance-rules-appendix-b.md is encoded here as data, and
consumed by validator.py (pre-generation gate + post-composition CV checks),
composer.py (layout constraints) and the frontend via `GET /rules`.

Design notes
------------
* Copy rules use *word-boundary* and *phrase-level* matching (see
  `contains_forbidden_term`). The original substring approach flagged
  "evergreen", "ginger" or "crumble" because they contain "green", "gin", "rum".
* A small list of SAFE_COMPOUNDS (e.g. "sugar free", "green tea") is stripped
  before matching so legitimate product descriptors are never blocked, while
  "free gift" or "greener planet" still hard-fail. This is the "flexibility
  within safe bounds" the brief asks for, without hard-coding exceptions in
  callers.
* Each error code maps to the Appendix B section it enforces (RULE_SOURCES) so
  the UI can explain *why* something was rejected.
"""

from __future__ import annotations

import re
from typing import Iterable

# ---------------------------------------------------------------------------
# 1. TESCO TAGS - the ONLY permitted tag strings (Appendix B §2)
# ---------------------------------------------------------------------------
TESCO_TAGS = [
    "Only at Tesco",
    "Available at Tesco",
    "Selected stores. While stocks last.",
]

TAG_RULES = {
    "mandatory_if_tesco_linked": True,
    "mandatory_platforms": ["pinterest"],  # none of the current social formats
    "allowed_texts": TESCO_TAGS,
}

PLATFORM_RULES = {
    "pinterest": {"tag_required": True},
    "instagram_story": {"tag_required": False},
    "facebook_feed": {"tag_required": False},
    "instagram_post": {"tag_required": False},
}

# ---------------------------------------------------------------------------
# 2. CLUBCARD (Appendix B §2 + §3)
# ---------------------------------------------------------------------------
CLUBCARD_CONSTRAINTS = {
    "no_cta": True,
    "no_promotional_text": True,
    "disclaimer_template": "Available in selected stores. Clubcard/app required. Ends {date}",
    "disclaimer_must_match_exactly": True,
    "date_format": "DD/MM",
    "flat_design": True,  # no gradients, no shadows on the tile
}

REQUIRED_TEXT_PATTERNS = {
    "tags_allowlist": [t.lower() for t in TESCO_TAGS],
    "clubcard_mandatory": "available in selected stores. clubcard/app required. ends dd/mm",
}

# ---------------------------------------------------------------------------
# 3. VALUE TILES - locked components (Appendix B §3)
# ---------------------------------------------------------------------------
VALUE_TILE_TYPES = ["New", "White Value Tile", "Clubcard Value Tile"]

TILE_SCHEMAS = {
    "New": {"editable": False, "default_text": "New"},
    "White Value Tile": {"editable_fields": ["price"], "style": "white_standard"},
    "Clubcard Value Tile": {
        "editable_fields": ["offer_price", "regular_price"],
        "mandatory_text": "Clubcard Price",
        "style": "flat",
    },
}

TILE_TEXT_RULES = {"apply_forbidden_terms": True, "apply_price_patterns": False}

MANDATORY_STRUCTURE = {"headline": True, "subhead": True, "logo": True, "packshot": True}

# ---------------------------------------------------------------------------
# 4. COPY RULES - hard fail (Appendix B §2)
# ---------------------------------------------------------------------------
# Matching is word-boundary / phrase based. Keep entries lowercase.
FORBIDDEN_TERMS: dict[str, list[str]] = {
    "competitions": [
        "competition",
        "competitions",
        "win",
        "winner",
        "winners",
        "win a",
        "chance to win",
        "prize",
        "prizes",
        "prize draw",
        "lucky draw",
        "enter now",
        "enter to win",
        "enter our draw",
        "enter the draw",
        "free entry",
        "contest",
        "giveaway",
        "sweepstake",
        "raffle",
        "scan to participate",
    ],
    "financial": [
        "money back",
        "money-back",
        "your money back",
        "guarantee",
        "guaranteed",
        "refund",
        "refunds",
        "risk-free",
        "risk free",
        "no questions asked",
        "cashback",
        "cash back",
    ],
    "claims": [
        "survey",
        "surveys",
        "survey says",
        "voted",
        "rated",
        "top rated",
        "highest rated",
        "best",
        "no.1",
        "no. 1",
        "number one",
        "number 1",
        "#1",
        "best in class",
        "clinically proven",
        "scientifically proven",
        "customer favourite",
        "customer favorite",
        "award-winning",
        "award winning",
        "leading brand",
        "uk's favourite",
        "nation's favourite",
    ],
    "sustainability": [
        "sustainable",
        "sustainably",
        "sustainability",
        "eco",
        "eco-friendly",
        "environment",
        "environmental",
        "environmentally",
        "environmentally friendly",
        "planet",
        "planet-friendly",
        "carbon",
        "carbon neutral",
        "net zero",
        "green",
        "greener",
        "recyclable",
        "recycled",
        "biodegradable",
        "compostable",
        "plastic-free",
        "plastic free",
        "earth-friendly",
        "climate",
    ],
    "charity": [
        "charity",
        "charities",
        "charitable",
        "donate",
        "donation",
        "donations",
        "proceeds",
        "proceeds go to",
        "partnership",
        "in partnership with",
        "supporting",
        "in support of",
        "fundraising",
        "fundraiser",
        "good cause",
    ],
    "tcs": [
        "terms and conditions",
        "terms & conditions",
        "terms apply",
        "t&cs",
        "t&c",
        "ts&cs",
        "subject to",
        "subject to availability",
        "conditions apply",
        "see website",
        "see in store",
        "exclusions apply",
    ],
    "tesco_bad_tags": [
        "exclusive at tesco",
        "exclusive to tesco",
        "tesco exclusive",
        "only available here",
        "tesco special",
        "available nationwide",
    ],
}

# Human-friendly category labels + suggested compliant rewrites for the auto-fix helper.
FORBIDDEN_CATEGORY_LABELS = {
    "competitions": "competition language",
    "financial": "money-back / guarantee claim",
    "claims": "unsubstantiated claim",
    "sustainability": "sustainability claim",
    "charity": "charity partnership reference",
    "tcs": "terms and conditions",
    "tesco_bad_tags": "non-approved Tesco tag wording",
}

FORBIDDEN_TERM_SUGGESTIONS = {
    "best": "great",
    "win": "enjoy",
    "guarantee": "promise of taste",
    "guaranteed": "always",
    "green": "fresh",
    "eco": "natural",
    "sustainable": "thoughtfully made",
    "planet": "home",
    "rated": "loved",
    "voted": "loved",
    "supporting": "for",
    "free": "included",
    "save": "enjoy",
    "deal": "range",
    "offer": "range",
    "discount": "range",
}

# Phrases that contain a banned token but are legitimate product descriptors. They are
# removed from the text *before* banned-term matching.
SAFE_COMPOUNDS = [
    r"\b(?:sugar|gluten|dairy|fat|lactose|nut|caffeine|alcohol|cruelty|palm[ -]oil|gm|gmo|"
    r"additive|preservative|wheat|soy|soya|egg|salt|guilt|hassle|mess|fuss|worry|allergen|"
    r"gelatine|gelatin|paraben|sulphate|sulfate|fragrance|plastic)[- ]free\b",
    r"\bgreen (?:tea|beans?|peppers?|apples?|grapes|olives?|salad|leaves|curry|chill?i|"
    r"onions?|lentils|veg|vegetables?|smoothies?|juice|pesto|tomatoes?|thai|goddess)\b",
    r"\bwinter\b",
]

# Regex patterns for price call-outs (Appendix B §2). Applied after safe-compound stripping.
PRICE_PATTERNS = [
    r"(?:\$|£|€|₹)\s?\d",  # currency amounts
    r"\d+(?:\.\d{1,2})?\s?%",  # percentages
    r"\b\d+p\b",  # pence
    r"\b(?:half|third|quarter)[ -]price\b",
    r"\b(?:money|pounds?|\d+%?|\d+p|£\d+)\s*off\b",
    r"\bfree\b",
    r"\bdiscounts?\b|\bdiscounted\b",
    r"\bdeals?\b",
    r"\b(?:special|limited|introductory|launch) offers?\b|\boffer (?:price|ends)\b|\bon offer\b",
    r"\bsale\b",
    r"\bsave\b|\bsavings?\b",
    r"\bcheaper\b|\bcheapest\b",
    r"\blimited time\b",
    r"\bbogof\b|\bbuy one,? get one\b|\bmultibuy\b|\b\d for (?:£|\d)",
    r"\brrp\b|\bprice (?:cut|drop|match)\b|\bprices? (?:slashed|down)\b",
]

# ---------------------------------------------------------------------------
# 5. FORMAT RULES - safe zones (Appendix B §4) and minimum font sizes (§6)
# ---------------------------------------------------------------------------
SAFE_ZONES = {
    "instagram_story": {"top": 200, "bottom": 250},
    "facebook_feed": {"top": 0, "bottom": 0},
    "instagram_post": {"top": 0, "bottom": 0},
}

FONT_CONSTRAINTS = {
    "brand_double": 20,
    "social": 20,
    "checkout_single": 10,
    "says": 12,
    "contrast_ratio": 4.5,  # WCAG AA
}

# Social media banners: 20px minimum for every text element (Appendix B §6).
MIN_FONT_SIZE_PX = {
    "facebook_feed": 20,
    "instagram_post": 20,
    "instagram_story": 20,
}
DEFAULT_MIN_FONT_SIZE_PX = 20

# ---------------------------------------------------------------------------
# 6. ALCOHOL (Appendix B §1)
# ---------------------------------------------------------------------------
ALCOHOL_RULES = {
    "lockup_text": "drinkaware.co.uk",
    "lockup_min_height": 20,
    "lockup_min_height_says": 12,
    "contrast_colors": ["black", "white"],
}

# Word-boundary matched. "drink"/"bottle" deliberately excluded (soft drinks, water).
ALCOHOL_KEYWORDS = [
    "alcohol",
    "alcoholic",
    "wine",
    "wines",
    "beer",
    "beers",
    "vodka",
    "gin",
    "spirit",
    "spirits",
    "whisky",
    "whiskey",
    "bourbon",
    "scotch",
    "rum",
    "tequila",
    "brandy",
    "cognac",
    "liqueur",
    "champagne",
    "prosecco",
    "cava",
    "ale",
    "pale ale",
    "ipa",
    "cider",
    "lager",
    "stout",
    "porter",
    "sake",
    "mead",
    "cocktail",
    "cocktails",
    "spritz",
    "aperol",
    "shandy",
    "alcopop",
    "abv",
    "merlot",
    "chardonnay",
    "sauvignon",
    "pinot",
    "rioja",
    "malbec",
    "shiraz",
]

ALCOHOL_DETECTION = {"stage": "pre_generation", "mandatory": True}

# ---------------------------------------------------------------------------
# 7. DESIGN / CTA / TEMPLATE RULES (Appendix B §3, §7)
# ---------------------------------------------------------------------------
DESIGN_RULES = {
    "packshot_spacing_double": 24,
    "packshot_spacing_single": 12,
    "visual_priority_cta": True,
}

LEP_TEMPLATE_RULES = {
    "background_color": "#FFFFFF",
    "font_color": "#00539F",
    "alignment": "left",
    "required_tag": "Selected stores. While stocks last.",
    "logo_position": "right_of_packshot",
    "cleaning_mode": "no_branded_content",
}

TEMPLATE_RULES = {
    "Standard": {"cta_allowed": True},
    "LEP": {"cta_allowed": False},
    "BRAND_AWARENESS": {"cta_allowed": True},
    "PRODUCT_LED": {"cta_allowed": False},
    "CLUBCARD": {"cta_allowed": False},
}
TEMPLATES = ["Standard", "LEP"]

CTA_RULES = {
    "default_allowed": True,
    "allowed_templates": ["Standard", "BRAND_AWARENESS"],
    # Canonical display forms. Matching is case-insensitive.
    "allowed_texts": ["Learn more", "View range", "Discover more", "Find out more"],
    "forbidden_texts": ["shop now", "buy now", "save now", "order now", "offer", "deal"],
}

PEOPLE_RULES = {"require_confirmation": True, "auto_fail": False}
FAIL_FAST_POLICY = {"auto_fix": False, "silent_ignore": False, "reject_on_violation": True}

EXPORT_RULES = {"max_file_kb": 500, "formats": ["png", "jpg"]}

# ---------------------------------------------------------------------------
# 8. ERROR CODES + where each rule comes from
# ---------------------------------------------------------------------------
ERROR_CODES = {
    "ALCOHOL_LOCKUP": "E001",
    "FORBIDDEN_TERM": "E002",
    "STRUCTURE_MISSING": "E003",
    "TILE_CONSTRAINT": "E004",
    "LEP_VIOLATION": "E005",
    "SAFE_ZONE_VIOLATION": "E006",
    "ACCESSIBILITY_FONT": "E007",
    "ACCESSIBILITY_CONTRAST": "E008",
    "TAG_COLLISION": "E009",
    "TAG_MISSING": "E010",
    "PACKSHOT_DISTANCE": "E011",
    "CTA_NOT_ALLOWED": "E012",
    "PACKSHOT_TOO_SMALL": "E013",
    "TILE_OVERLAP": "E014",
    "EXPORT_TOO_LARGE": "E015",
    "PEOPLE_DETECTED": "W001",
    "PACKSHOT_OFF_CENTER": "W002",
}

RULE_SOURCES = {
    "E001": "Appendix B §1 Alcohol - Drinkaware lock-up",
    "E002": "Appendix B §2 Copy rules",
    "E003": "Appendix B §3 Mandatory structure",
    "E004": "Appendix B §3 Value tile",
    "E005": "Low Everyday Price template",
    "E006": "Appendix B §4 Social safe zone",
    "E007": "Appendix B §6 Minimum font size",
    "E008": "Appendix B §6 WCAG AA contrast",
    "E009": "Appendix B §2 Tesco tags",
    "E010": "Appendix B §2 Tesco tags",
    "E011": "Appendix B §7 Packshot safe zone",
    "E012": "Appendix B §3 CTA",
    "E013": "Packshot quality",
    "E014": "Appendix B §3 Value tile overlap",
    "E015": "Brief - exports must be under 500 KB",
    "W001": "Appendix B §5 Photography of people",
    "W002": "Packshot composition",
}


# ---------------------------------------------------------------------------
# 9. MATCHING HELPERS
# ---------------------------------------------------------------------------
def _boundary_pattern(term: str) -> re.Pattern:
    """Compile a term so it only matches as a whole word / phrase."""
    escaped = re.escape(term.lower()).replace(r"\ ", r"\s+")
    prefix = r"(?<![\w&])" if term[0].isalnum() or term[0] in "#£$" else ""
    suffix = r"(?![\w&])" if term[-1].isalnum() else ""
    return re.compile(prefix + escaped + suffix, re.IGNORECASE)


_FORBIDDEN_COMPILED: dict[str, list[tuple[str, re.Pattern]]] = {
    category: [(term, _boundary_pattern(term)) for term in terms]
    for category, terms in FORBIDDEN_TERMS.items()
}
_SAFE_COMPILED = [re.compile(p, re.IGNORECASE) for p in SAFE_COMPOUNDS]
_PRICE_COMPILED = [re.compile(p, re.IGNORECASE) for p in PRICE_PATTERNS]
_ALCOHOL_COMPILED = [_boundary_pattern(k) for k in ALCOHOL_KEYWORDS]


def normalise_copy(text: str) -> str:
    """Lowercase, collapse whitespace and strip legitimate compound descriptors."""
    text = " ".join((text or "").lower().split())
    for pattern in _SAFE_COMPILED:
        text = pattern.sub(" ", text)
    return text


def find_forbidden_terms(text: str) -> list[dict]:
    """Return every banned term found: [{term, category, label, suggestion}]."""
    cleaned = normalise_copy(text)
    hits = []
    seen = set()
    for category, compiled in _FORBIDDEN_COMPILED.items():
        for term, pattern in compiled:
            if pattern.search(cleaned) and term not in seen:
                seen.add(term)
                hits.append(
                    {
                        "term": term,
                        "category": category,
                        "label": FORBIDDEN_CATEGORY_LABELS.get(category, category),
                        "suggestion": FORBIDDEN_TERM_SUGGESTIONS.get(term),
                    }
                )
    return hits


def contains_forbidden_term(text: str) -> bool:
    return bool(find_forbidden_terms(text))


def find_price_callouts(text: str) -> list[str]:
    """Return the matched price/discount fragments in the copy."""
    cleaned = normalise_copy(text)
    hits = []
    for pattern in _PRICE_COMPILED:
        match = pattern.search(cleaned)
        if match:
            hits.append(match.group(0))
    return hits


def contains_alcohol_keyword(text: str) -> bool:
    cleaned = " ".join((text or "").lower().split())
    return any(p.search(cleaned) for p in _ALCOHOL_COMPILED)


def is_allowed_cta(text: str | None) -> bool:
    if not text:
        return True
    return text.strip().lower() in {t.lower() for t in CTA_RULES["allowed_texts"]}


def min_font_size_for(format_name: str) -> int:
    return MIN_FONT_SIZE_PX.get(format_name, DEFAULT_MIN_FONT_SIZE_PX)


def public_rules() -> dict:
    """JSON-safe rule summary served by GET /rules so the UI never hard-codes rules."""
    return {
        "tesco_tags": TESCO_TAGS,
        "value_tile_types": VALUE_TILE_TYPES,
        "templates": TEMPLATES,
        "cta_allowed_texts": CTA_RULES["allowed_texts"],
        "alcohol_keywords": ALCOHOL_KEYWORDS,
        "forbidden_terms": FORBIDDEN_TERMS,
        "forbidden_category_labels": FORBIDDEN_CATEGORY_LABELS,
        "safe_zones": SAFE_ZONES,
        "min_font_size_px": MIN_FONT_SIZE_PX,
        "contrast_ratio": FONT_CONSTRAINTS["contrast_ratio"],
        "clubcard_disclaimer": CLUBCARD_CONSTRAINTS["disclaimer_template"],
        "export_max_kb": EXPORT_RULES["max_file_kb"],
        "error_codes": ERROR_CODES,
        "rule_sources": RULE_SOURCES,
    }


def iter_all_terms() -> Iterable[str]:
    for terms in FORBIDDEN_TERMS.values():
        yield from terms
