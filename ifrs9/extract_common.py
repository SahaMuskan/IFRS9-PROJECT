"""Shared helpers for the section extractors."""
from __future__ import annotations

from typing import Optional

from .config import normalise
from .pdfdoc import PdfDocument
from .schema import Citation
from .tables import Table, Row, build_tables


def cite(doc: PdfDocument, pdf_index: int, source_label: str, detail: str = "") -> Citation:
    return Citation(
        pdf_index=pdf_index,
        printed_page=doc.printed(pdf_index),
        source_label=source_label,
        detail=detail,
    )


def tables_for_pages(doc: PdfDocument, pages: list[int]) -> list[tuple[int, Table]]:
    """Build reconstructed tables for the given pages (dedup, preserve order)."""
    out: list[tuple[int, Table]] = []
    seen: set[int] = set()
    for i in pages:
        if i in seen:
            continue
        seen.add(i)
        for t in build_tables(doc.page_words(i), i, doc.page_text(i)):
            out.append((i, t))
    return out


def row_total(row: Row) -> Optional[float]:
    """Across-stage total = last populated numeric cell in the row."""
    nums = row.nums()
    for v in reversed(nums):
        if v is not None:
            return v
    return None


def row_first(row: Row) -> Optional[float]:
    for v in row.nums():
        if v is not None:
            return v
    return None


def label_is(label: str, synonyms: list[str]) -> bool:
    lab = normalise(label)
    return any(normalise(s) in lab for s in synonyms)


def page_caption_near(doc: PdfDocument, pdf_index: int, table: Table) -> str:
    """Best-effort human caption for a table: its own caption, else a heading
    line from the page text."""
    if table.caption and not table.caption.strip().isdigit():
        return table.caption.strip()[:90]
    text = doc.page_text(pdf_index) or ""
    for line in text.splitlines():
        s = line.strip()
        if 6 <= len(s) <= 80 and not any(ch.isdigit() for ch in s):
            return s
    return ""


def fmt_unit(unit: Optional[str]) -> str:
    return unit or ""


def get_core_totals(core_section):
    """Read (gross, ecl, net, unit) totals from an already-built core Section."""
    g = e = n = unit = None
    for tb in core_section.tables:
        for row in tb.rows:
            if len(row) < 2:
                continue
            lab = str(row[0].value).lower()
            c = row[1]
            if not isinstance(c.value, (int, float)):
                continue
            if "gross" in lab and g is None:
                g, unit = c.value, c.unit
            elif "impairment" in lab and e is None:
                e = c.value
            elif lab.startswith("net") and n is None:
                n = c.value
                unit = unit or c.unit
    return g, e, n, unit
