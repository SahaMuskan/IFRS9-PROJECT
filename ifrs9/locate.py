"""Locate candidate pages for each section by scoring keyword presence.

Returns, per section, a ranked list of pdf page indices. Extractors then work
through the top candidates. This keeps us from scanning all 281 pages with the
expensive table reconstruction.
"""
from __future__ import annotations

from .config import SECTION_KEYWORDS, normalise
from .pdfdoc import PdfDocument


def score_pages(doc: PdfDocument) -> dict[int, dict[str, float]]:
    """pdf_index -> {section_key: score}."""
    scores: dict[int, dict[str, float]] = {}
    for i in range(doc.num_pages):
        text = normalise(doc.page_text(i))
        if not text:
            continue
        page_scores: dict[str, float] = {}
        for section, phrases in SECTION_KEYWORDS.items():
            s = 0.0
            for phrase, weight in phrases:
                if phrase in text:
                    s += weight
            if s > 0:
                page_scores[section] = s
        if page_scores:
            scores[i] = page_scores
    return scores


def ranked_pages(doc: PdfDocument, section: str, top_n: int = 25,
                 min_score: float = 1.0) -> list[int]:
    scores = score_pages(doc)
    ranked = sorted(
        (i for i, ps in scores.items() if ps.get(section, 0) >= min_score),
        key=lambda i: scores[i].get(section, 0),
        reverse=True,
    )
    return ranked[:top_n]


def all_ranked(doc: PdfDocument, top_n: int = 25) -> dict[str, list[int]]:
    scores = score_pages(doc)
    out: dict[str, list[int]] = {}
    for section in SECTION_KEYWORDS:
        ranked = sorted(
            (i for i, ps in scores.items() if ps.get(section, 0) >= 1.0),
            key=lambda i: scores[i].get(section, 0),
            reverse=True,
        )
        out[section] = ranked[:top_n]
    return out
