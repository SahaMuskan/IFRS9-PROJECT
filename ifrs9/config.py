"""Synonym dictionaries, section keyword maps, scenario-name sets and unit tokens.

Everything the heuristics key off lives here so that adapting to a new firm is a
matter of extending these lists, not editing extractor logic.

All matching is done case-insensitively on normalised whitespace. Keep phrases
lower-case here.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# Monetary units
# ---------------------------------------------------------------------------
# Token -> (currency_symbol, multiplier_to_base_currency_units, display)
# We keep figures in their disclosed scale (we do NOT rescale), but record the
# unit so it can be rendered explicitly. multiplier is informational only.
UNIT_TOKENS: dict[str, dict] = {
    "£m": {"currency": "GBP", "scale": "million", "display": "£m"},
    "£bn": {"currency": "GBP", "scale": "billion", "display": "£bn"},
    "£000": {"currency": "GBP", "scale": "thousand", "display": "£000"},
    "$m": {"currency": "USD", "scale": "million", "display": "$m"},
    "$bn": {"currency": "USD", "scale": "billion", "display": "$bn"},
    "€m": {"currency": "EUR", "scale": "million", "display": "€m"},
}

# Phrases that appear in note pre-ambles announcing the scale, mapped to a token.
UNIT_PREAMBLE_PATTERNS: list[tuple[str, str]] = [
    (r"in\s+£\s*millions?", "£m"),
    (r"£\s*million", "£m"),
    (r"in\s+£\s*billions?", "£bn"),
    (r"£\s*billion", "£bn"),
    (r"in\s+£\s*thousands?", "£000"),
    (r"\$\s*million", "$m"),
    (r"in\s+\$\s*millions?", "$m"),
    (r"€\s*million", "€m"),
]

# Tokens that, appearing inside or beside a table header, indicate its unit.
UNIT_HEADER_TOKENS: list[str] = ["£m", "£bn", "£000", "$m", "$bn", "€m"]


# ---------------------------------------------------------------------------
# Section locator keywords  (used by locate.py to rank candidate pages)
# Each section -> list of (phrase, weight). A page's score for a section is the
# sum of weights of phrases it contains. Higher weight = more diagnostic.
# ---------------------------------------------------------------------------
SECTION_KEYWORDS: dict[str, list[tuple[str, float]]] = {
    "core": [
        ("loans and advances at amortised cost", 3.0),
        ("loans and advances to customers", 3.0),
        ("financial assets at amortised cost", 2.0),
        ("gross carrying amount", 2.0),
        ("impairment allowance", 2.0),
        ("expected credit loss", 1.5),
        ("net carrying amount", 1.5),
        ("coverage ratio", 2.0),
        ("trade receivables", 1.0),
    ],
    "staging": [
        ("stage 1", 1.5),
        ("stage 2", 1.5),
        ("stage 3", 1.5),
        ("stage 1 stage 2 stage 3", 4.0),  # header row with all three adjacent
        ("poci", 1.0),
        ("gross exposure", 1.5),
        ("ecl allowance", 1.5),
        ("coverage", 1.0),
    ],
    "movement": [
        ("reconciliation", 2.0),
        ("movement", 1.5),
        ("opening balance", 2.5),
        ("at 1 january", 2.5),
        ("closing balance", 2.5),
        ("at 31 december", 1.0),
        ("transfers", 2.0),
        ("transfers from stage", 3.0),
        ("written off", 1.5),
        ("write-offs", 1.5),
        ("amounts written off", 2.0),
        ("ecl flow statement", 4.0),
        ("net remeasurement", 1.5),
    ],
    "model": [
        ("significant increase in credit risk", 3.0),
        ("sicr", 2.0),
        ("scenario", 1.0),
        ("scenario weight", 3.0),
        ("probability weight", 3.0),
        ("multiple economic scenarios", 3.0),
        ("30 days past due", 2.5),
        ("90 days past due", 2.0),
        ("backstop", 2.5),
        ("post model adjustment", 3.0),
        ("post-model adjustment", 3.0),
        ("management adjustment", 2.5),
        ("judgemental adjustment", 3.0),
        ("economic uncertainty", 2.5),
        ("overlay", 2.0),
        ("pma", 1.5),
        ("climate", 1.0),
        ("pd, lgd", 2.0),
        ("probability of default", 1.5),
        ("watchlist", 1.5),
    ],
}


# ---------------------------------------------------------------------------
# Row-label synonyms for the quantitative tables (Sections 1-3)
# A label group maps a canonical field to the phrases banks use for it.
# Order matters only for reporting; matching tries all.
# ---------------------------------------------------------------------------
GROSS_SYNONYMS: list[str] = [
    "gross carrying amount",
    "gross exposure",
    "gross receivables",
    "gross customer receivables",
    "loans and advances to customers",
    "loans and advances at amortised cost",
    "customer loans",
    "loans to customers",
    "trade receivables",
    "financial assets at amortised cost",
    "gross loans",
    "gross balance",
]

# Proxy gross labels for banks (used when literal "gross receivables" absent).
# Mapped to the explanatory note we attach when used.
GROSS_PROXY_LABELS: dict[str, str] = {
    "loans and advances to customers": (
        "Bank discloses 'loans and advances to customers' rather than 'gross receivables'; "
        "used as the closest gross pre-ECL exposure."
    ),
    "loans and advances at amortised cost": (
        "Bank discloses 'loans and advances at amortised cost'; the gross figure is the "
        "pre-ECL exposure."
    ),
    "gross exposure": (
        "Bank labels the pre-ECL figure 'gross exposure'; used as gross receivables equivalent."
    ),
    "financial assets at amortised cost": (
        "Closest equivalent for an amortised-cost portfolio; used as gross exposure."
    ),
}

ECL_SYNONYMS: list[str] = [
    "expected credit loss allowance",
    "expected credit losses",
    "ecl allowance",
    "ecl",
    "impairment allowance",
    "impairment loss allowance",
    "loss allowance",
    "allowance for impairment",
    "allowance for expected credit losses",
    "provision for impairment",
    "impairment provisions",
    "provision",
]

NET_SYNONYMS: list[str] = [
    "net carrying amount",
    "net exposure",
    "net receivables",
    "net loans and advances",
    "carrying amount",
    "net balance",
]

NET_BEFORE_ECL_SYNONYMS: list[str] = [
    "net receivables before ecl",
    "net before ecl",
    "net of deferred income",  # some firms net deferred fees before ECL
]

COVERAGE_SYNONYMS: list[str] = [
    "coverage ratio",
    "coverage",
    "ecl coverage",
    "impairment coverage",
]


# ---------------------------------------------------------------------------
# Staging labels
# ---------------------------------------------------------------------------
STAGE_LABELS: dict[str, list[str]] = {
    "stage1": ["stage 1", "stage1"],
    "stage2": ["stage 2", "stage2"],
    "stage3": ["stage 3", "stage3"],
    "poci": ["poci", "purchased or originated credit-impaired",
             "purchased or originated credit impaired"],
    "total": ["total"],
}


# ---------------------------------------------------------------------------
# Movement-bridge line synonyms -> canonical simplified bridge rows.
# 'charge' captures P&L / income-statement movement lines; 'writeoff' kept separate.
# Unmatched source lines are preserved under their own label (mapped, not invented).
# ---------------------------------------------------------------------------
MOVEMENT_ROWS: dict[str, list[str]] = {
    "opening": ["opening balance", "at 1 january", "as at 1 january",
                "as at january", "at january", "balance at 1 january", "opening"],
    "transfers": ["transfers", "transfer to stage", "transfers from stage",
                  "transfers between stages", "net transfers"],
    "charge": ["income statement", "income statement (releases)/charges",
               "impairment charge", "impairment (release)/charge",
               "charge to the income statement", "net impairment charge",
               "charge / (release)", "(release)/charge", "p&l charge",
               "changes in risk parameters", "net remeasurement",
               "net re-measurement", "new financial assets",
               "remeasurement", "provision movement", "changes in ecl"],
    "writeoff": ["write-offs", "write offs", "written off", "amounts written off",
                 "amounts written-off", "write-off"],
    "fx_other": ["currency translation", "foreign exchange", "other adjustments",
                 "currency translation and other adjustments", "disposals",
                 "business activity", "final repayments", "net drawdowns"],
    "closing": ["closing balance", "at 31 december", "as at 31 december",
                "as at december", "at december", "balance at 31 december", "closing"],
}


# ---------------------------------------------------------------------------
# Section 4 — model design extraction targets
# ---------------------------------------------------------------------------
# Known scenario-name vocabularies across firms (used to recognise weight tables).
SCENARIO_NAME_TOKENS: list[str] = [
    "baseline", "base case", "base scenario", "central",
    "upside", "upside 1", "upside 2", "moderate upside", "strong upside",
    "downside", "downside 1", "downside 2", "moderate downside",
    "severe downside", "extreme downside", "adverse",
    "weighted",
]

SICR_PHRASES: list[str] = [
    "significant increase in credit risk",
    "sicr",
]

BACKSTOP_PHRASES: dict[str, list[str]] = {
    "dpd30": ["30 days past due", "30 dpd", "more than 30 days past due",
              "30 calendar days past due"],
    "dpd90": ["90 days past due", "90 dpd", "more than 90 days past due",
              "article 178", "definition of default"],
}

OVERLAY_PHRASES: list[str] = [
    "post model adjustment", "post-model adjustment", "pma", "pmas",
    "management adjustment", "management overlay", "overlay", "overlays",
    "judgemental adjustment", "judgemental adjustments", "ja", "jas",
    "economic uncertainty", "economic uncertainty adjustment",
    "in-model adjustment", "out-of-model adjustment",
]

CLIMATE_PHRASES: list[str] = [
    "climate", "climate-related", "climate overlay", "climate risk",
    "physical risk", "transition risk",
]

BUILDING_BLOCK_PHRASES: list[str] = [
    "pd", "probability of default",
    "lgd", "loss given default",
    "ead", "exposure at default",
]


# ---------------------------------------------------------------------------
# Business-model / comparability tags (rule-based, evidence-cited)
# tag -> phrases whose presence implies the tag
# ---------------------------------------------------------------------------
BUSINESS_MODEL_TAGS: dict[str, list[str]] = {
    "ring-fenced UK retail/commercial bank": [
        "ring-fenced", "ring fenced", "ring-fenced bank"],
    "mortgage-weighted retail portfolio": [
        "retail mortgages", "residential mortgages", "home loans", "buy-to-let"],
    "credit-card / unsecured consumer lending": [
        "credit cards", "unsecured", "consumer finance", "personal loans"],
    "corporate / commercial lending": [
        "corporate loans", "commercial banking", "wholesale", "business banking"],
    "amortised-cost banking book": [
        "amortised cost", "loans and advances at amortised cost"],
}

# Segment captions used to characterise portfolio mix (firm-tolerant).
SEGMENT_CAPTIONS: list[str] = [
    "retail mortgages", "residential mortgages",
    "retail credit cards", "credit cards",
    "retail other", "personal loans", "consumer finance",
    "corporate loans", "corporate & commercial banking",
    "retail & business banking", "business banking",
    "wholesale", "corporate centre",
]


def normalise(text: str) -> str:
    """Lower-case and collapse internal whitespace for robust phrase matching."""
    import re
    return re.sub(r"\s+", " ", (text or "").lower()).strip()
