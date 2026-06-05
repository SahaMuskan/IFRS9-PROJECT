"""Section 4 - Model design details.

Largely qualitative, so (per the agreed rules-only design) we extract quoted
snippets with page citations rather than fabricating normalised prose. Tabular
items (scenario weights) are parsed where reconstructable. Each item is marked
EXACT (phrase found verbatim) or NOT_DISCLOSED.
"""
from __future__ import annotations

import re
from typing import Optional

from .config import (normalise, SICR_PHRASES, BACKSTOP_PHRASES, OVERLAY_PHRASES,
                     CLIMATE_PHRASES, BUILDING_BLOCK_PHRASES, SCENARIO_NAME_TOKENS)
from .extract_common import cite, tables_for_pages
from .schema import Cell, Status, Confidence, Section, TableBlock

_NUM_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}


def _sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text or "")
    return re.split(r"(?<=[.;])\s+", text)


def _find_snippet(doc, pages: list[int], phrases: list[str],
                  max_len: int = 320) -> Optional[tuple[str, int]]:
    """First sentence on the highest-ranked page containing any phrase."""
    for i in pages:
        low = normalise(doc.page_text(i))
        if not any(normalise(p) in low for p in phrases):
            continue
        for sent in _sentences(doc.page_text(i)):
            sl = normalise(sent)
            if any(normalise(p) in sl for p in phrases) and len(sent.strip()) > 12:
                s = sent.strip()
                return (s[:max_len] + ("…" if len(s) > max_len else ""), i)
    return None


def _item(doc, label, snippet_page, note="") -> Cell:
    if snippet_page is None:
        return Cell(label, None, None, Status.NOT_DISCLOSED, Confidence.LOW, None, note)
    snippet, pidx = snippet_page
    return Cell(label, snippet, None, Status.EXACT, Confidence.MEDIUM,
                cite(doc, pidx, "Accounting policy / risk review"), note)


def _scenario_weights_table(doc, pages: list[int]) -> Optional[TableBlock]:
    """Find a small table dominated by scenario-name labels and % values."""
    for pidx, t in tables_for_pages(doc, pages):
        hay = normalise(" ".join(c.header for c in t.columns) +
                        " " + " ".join(r.label for r in t.rows))
        hits = sum(1 for tok in SCENARIO_NAME_TOKENS if tok in hay)
        # rows containing percentage-like values
        pct_rows = [r for r in t.rows
                    if any(v is not None and 0 <= (v if v is not None else -1) <= 100
                           for v in r.nums())]
        if hits >= 3 and pct_rows:
            block = TableBlock(
                title="Scenario probability weights (as disclosed)",
                columns=["Row"] + [c.header.strip()[:18] or f"c{j}"
                                   for j, c in enumerate(t.columns)],
                citation=cite(doc, pidx, "Economic scenarios / weightings"))
            for r in t.rows:
                if not r.label.strip() and all(v is None for v in r.nums()):
                    continue
                cells = [Cell("row", r.label.strip())]
                for v in r.values:
                    cells.append(Cell("v", v, None, Status.EXACT, Confidence.MEDIUM))
                block.rows.append(cells)
            block.note = ("Scenario weights as disclosed; row/column labels are "
                          "reconstructed from the source table.")
            return block
    return None


def _count_scenarios(doc, pages: list[int]) -> Optional[tuple[str, int]]:
    for i in pages:
        low = normalise(doc.page_text(i))
        m = re.search(r"\b(two|three|four|five|six|seven)[- ]scenario", low)
        if m:
            return (m.group(1), i)
        m = re.search(r"\b(two|three|four|five|six|seven)\s+(?:economic\s+)?scenarios", low)
        if m:
            return (m.group(1), i)
    return None


def extract_model(doc, pages: list[int]) -> Section:
    sec = Section(key="model", title="4) Model Design Details")

    # Number of scenarios + names
    cnt = _count_scenarios(doc, pages)
    if cnt:
        word, pidx = cnt
        sec.items.append(Cell("Number of scenarios", f"{_NUM_WORDS.get(word, word)} "
                              f"({word}-scenario model)", None, Status.EXACT,
                              Confidence.MEDIUM, cite(doc, pidx, "Economic scenarios")))
    else:
        sec.missing.append("number of scenarios")

    # Scenario names (tokens present on the weights/scenario pages)
    names_found: list[str] = []
    names_pidx = None
    for i in pages:
        low = normalise(doc.page_text(i))
        present = [tok for tok in SCENARIO_NAME_TOKENS
                   if tok in low and tok not in ("weighted",)]
        if len(present) >= 3:
            names_found = present
            names_pidx = i
            break
    if names_found:
        sec.items.append(Cell("Scenario names", ", ".join(sorted(set(names_found))),
                              None, Status.EXACT, Confidence.MEDIUM,
                              cite(doc, names_pidx, "Economic scenarios")))
    else:
        sec.missing.append("scenario names")

    # Scenario weights table
    wt = _scenario_weights_table(doc, pages)
    if wt:
        sec.tables.append(wt)
    else:
        sec.missing.append("scenario weights table")

    # Qualitative snippets
    specs = [
        ("ECL framework / building blocks",
         BUILDING_BLOCK_PHRASES + ["expected credit loss", "three-stage", "12-month ecl",
                                   "lifetime ecl"], ""),
        ("SICR / Stage 2 design", SICR_PHRASES, ""),
        ("Backstop — 30 days past due", BACKSTOP_PHRASES["dpd30"], ""),
        ("Backstop — default / 90 days past due", BACKSTOP_PHRASES["dpd90"], ""),
        ("Management adjustments / PMAs / overlays", OVERLAY_PHRASES, ""),
        ("Economic uncertainty adjustment", ["economic uncertainty"], ""),
        ("Climate overlay / treatment", CLIMATE_PHRASES, ""),
    ]
    for label, phrases, note in specs:
        res = _find_snippet(doc, pages, phrases)
        sec.items.append(_item(doc, label, res, note))
        if res is None:
            sec.missing.append(label)

    sec.notes.append("Qualitative items are verbatim snippets located by keyword, "
                     "with page citations; they are not paraphrased. Review the cited "
                     "page for full context.")
    return sec
