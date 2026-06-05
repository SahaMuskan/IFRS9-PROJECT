"""Unit detection and number normalisation.

We do NOT rescale figures (a £m table stays in £m); we only *detect and record*
the governing unit so it can be rendered explicitly, and we normalise numeric
tokens consistently:
  - parentheses        -> negative           "(343)"   -> -343.0
  - dash / em-dash     -> None (not zero)    "—", "-"  -> None
  - thousands sep      -> stripped           "217,486" -> 217486.0
  - percent            -> float + percent flag
"""
from __future__ import annotations

import re
from typing import Optional

from .config import UNIT_HEADER_TOKENS, UNIT_PREAMBLE_PATTERNS, normalise

# A monetary/number token: optional parens, optional leading minus, digits with
# optional thousands separators and decimals, optional trailing %.
_NUM_RE = re.compile(
    r"^\(?-?\s*£?\$?€?\s*\d{1,3}(?:,\d{3})*(?:\.\d+)?\s*%?\)?$"
)
_DASHES = {"-", "–", "—", "―", "−", "n/a", "na", "nil"}


def is_number_token(tok: str) -> bool:
    t = (tok or "").strip()
    if not t:
        return False
    if t.lower() in _DASHES:
        return True  # represents a disclosed "no value" -> None
    return bool(_NUM_RE.match(t))


def parse_number(tok: str) -> Optional[float]:
    """Return float value, or None for blank/dash. Raises nothing; non-numbers -> None."""
    if tok is None:
        return None
    t = str(tok).strip()
    if not t or t.lower() in _DASHES:
        return None
    neg = False
    if t.startswith("(") and t.endswith(")"):
        neg = True
        t = t[1:-1].strip()
    t = t.replace("£", "").replace("$", "").replace("€", "").replace("%", "")
    t = t.replace(",", "").replace(" ", "").replace(" ", "")
    if t in ("", "-"):
        return None
    try:
        v = float(t)
    except ValueError:
        return None
    return -v if neg else v


def is_percent_token(tok: str) -> bool:
    return "%" in (tok or "")


def detect_unit_in_text(text: str) -> Optional[str]:
    """Detect a unit token directly present in a string (e.g. a header cell)."""
    if not text:
        return None
    low = text.lower()
    # direct tokens first (longest first so '£bn' wins over a bare match)
    for tok in sorted(UNIT_HEADER_TOKENS, key=len, reverse=True):
        if tok in low:
            return tok
    return None


def detect_unit_from_preamble(text: str) -> Optional[str]:
    """Detect a unit from a note pre-amble ('all amounts in £ millions')."""
    low = normalise(text)
    for pat, tok in UNIT_PREAMBLE_PATTERNS:
        if re.search(pat, low):
            return tok
    return None


def detect_table_unit(header_text: str, context_text: str = "") -> Optional[str]:
    """Best-effort unit for a table: header tokens take priority, then context
    pre-amble (the surrounding page text / caption)."""
    return (
        detect_unit_in_text(header_text)
        or detect_unit_from_preamble(header_text)
        or detect_unit_in_text(context_text)
        or detect_unit_from_preamble(context_text)
    )
