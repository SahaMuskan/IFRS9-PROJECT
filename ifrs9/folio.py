"""Printed-folio detection.

Annual reports print their own page number ("folio") which differs from the PDF
page index. We need the folio for human-meaningful citations ("printed p.103").

The naive approach (regex on the text flow) produced false positives in
profiling, so we work from word *bounding boxes*: only integers sitting in the
top/bottom margin band of the page are folio candidates. We then pick the single
global offset k that best explains the candidates across the whole document
(printed = pdf_index + k), which is robust to stray numbers on any one page.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Optional

_INT_RE = re.compile(r"^\d{1,4}$")


@dataclass
class FolioMap:
    offset: Optional[int]                 # global printed = pdf_index + offset
    detected: dict[int, bool]             # pdf_index -> was folio physically seen
    labels: dict[int, Optional[str]]      # pdf_index -> printed label (str) or None

    def printed(self, pdf_index: int) -> Optional[str]:
        return self.labels.get(pdf_index)


def _margin_candidates(page, band_frac: float = 0.10) -> list[int]:
    """Integers appearing in the top or bottom margin band of a page."""
    h = page.height or 1.0
    top_cut = h * band_frac
    bot_cut = h * (1.0 - band_frac)
    out: list[int] = []
    try:
        words = page.extract_words(use_text_flow=False, keep_blank_chars=False)
    except Exception:
        return out
    for w in words:
        txt = (w.get("text") or "").strip()
        if not _INT_RE.match(txt):
            continue
        top = w.get("top", 0.0)
        bottom = w.get("bottom", h)
        in_header = bottom <= top_cut
        in_footer = top >= bot_cut
        if in_header or in_footer:
            val = int(txt)
            if 1 <= val <= 2000:           # plausible folio range
                out.append(val)
    return out


def build_folio_map(pages) -> FolioMap:
    """`pages` is a list of pdfplumber pages (already opened)."""
    candidates: dict[int, list[int]] = {}
    for i, page in enumerate(pages):
        candidates[i] = _margin_candidates(page)

    # Vote for the offset k that makes (pdf_index + k) appear as a margin
    # candidate on as many pages as possible.
    votes: Counter[int] = Counter()
    for i, cands in candidates.items():
        for c in cands:
            votes[c - i] += 1

    offset: Optional[int] = None
    if votes:
        offset = votes.most_common(1)[0][0]

    detected: dict[int, bool] = {}
    labels: dict[int, Optional[str]] = {}
    for i in range(len(pages)):
        if offset is None:
            labels[i] = None
            detected[i] = False
            continue
        expected = i + offset
        seen = expected in candidates.get(i, [])
        detected[i] = seen
        labels[i] = str(expected) if expected >= 1 else None
    return FolioMap(offset=offset, detected=detected, labels=labels)
