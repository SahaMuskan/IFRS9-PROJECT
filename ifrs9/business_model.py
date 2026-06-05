"""Business model + portfolio comparability tags (rule-based, evidence-cited)."""
from __future__ import annotations

from .config import BUSINESS_MODEL_TAGS, SEGMENT_CAPTIONS, normalise
from .extract_common import cite
from .schema import Cell, Status, Confidence


def determine_business_model(doc, scan_pages: list[int]) -> tuple[list[Cell], list[str]]:
    """Return (business_model cells, comparability bullet strings)."""
    # cache normalised text for the scan pages
    page_text = {i: normalise(doc.page_text(i)) for i in scan_pages}
    tags: list[Cell] = []
    for tag, phrases in BUSINESS_MODEL_TAGS.items():
        for i in scan_pages:
            if any(p in page_text[i] for p in phrases):
                tags.append(Cell(tag, True, None, Status.EXACT, Confidence.MEDIUM,
                                 cite(doc, i, "Business model evidence")))
                break

    # portfolio segments present (for comparability framing)
    seen_segments: list[str] = []
    for seg in SEGMENT_CAPTIONS:
        for i in scan_pages:
            if seg in page_text[i]:
                if seg not in seen_segments:
                    seen_segments.append(seg)
                break

    comparability: list[str] = []
    if tags:
        comparability.append("Business model tags: " + "; ".join(t.label for t in tags) + ".")
    if seen_segments:
        comparability.append("Portfolio segments disclosed: " +
                             ", ".join(seen_segments[:8]) + ".")
    comparability.append("Peer comparability should weight portfolio mix (mortgage vs "
                         "unsecured vs corporate), entity scope (group vs ring-fenced), "
                         "and reporting unit (£m/£bn) when benchmarking coverage ratios.")
    return tags, comparability
