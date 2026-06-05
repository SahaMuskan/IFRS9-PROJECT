"""Typed data model for extracted IFRS 9 disclosures.

Every extracted figure is a ``Cell`` carrying its value, unit, disclosure status,
confidence, citation and an optional note. Rows that could not be found are NOT
emitted as cells; instead the field name is recorded in the owning section's
``missing`` list (surfaced in Section 5). This is how "never hallucinate" is
enforced structurally.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Optional


class Status(str, Enum):
    EXACT = "EXACT"            # read directly from a synonym-labelled cell
    PROXY = "PROXY"            # read from a near-equivalent label (note explains)
    DERIVED = "DERIVED"        # computed (coverage, net, aggregation)
    NOT_DISCLOSED = "NOT_DISCLOSED"


class Confidence(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


@dataclass
class Citation:
    """Where a figure came from. printed_page is the page number printed on the
    page (preferred for human citation); pdf_index is the 0-based PDF page."""
    pdf_index: int
    printed_page: Optional[str] = None
    source_label: str = ""        # table caption / section title
    detail: str = ""              # optional extra locator (e.g. "row: Total")

    def human(self) -> str:
        where = f"printed p.{self.printed_page}" if self.printed_page else f"PDF p.{self.pdf_index + 1}"
        bits = [where]
        if self.source_label:
            bits.append(self.source_label)
        if self.detail:
            bits.append(self.detail)
        return " — ".join(bits)


@dataclass
class Cell:
    """A single extracted/derived figure or text value."""
    label: str
    value: Any                              # number, str, or None
    unit: Optional[str] = None              # e.g. "£m"
    status: Status = Status.EXACT
    confidence: Confidence = Confidence.HIGH
    citation: Optional[Citation] = None
    note: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d["status"] = self.status.value
        d["confidence"] = self.confidence.value
        if self.citation is not None:
            d["citation_human"] = self.citation.human()
        return d


@dataclass
class TableBlock:
    """A rendered sub-table: column headers + rows of Cells, plus a caption/cite."""
    title: str
    columns: list[str]
    rows: list[list[Cell]] = field(default_factory=list)
    citation: Optional[Citation] = None
    note: str = ""

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "columns": self.columns,
            "rows": [[c.to_dict() for c in row] for row in self.rows],
            "citation_human": self.citation.human() if self.citation else None,
            "note": self.note,
        }


@dataclass
class Section:
    """One of the five report subsections for a firm."""
    key: str                                  # core | staging | movement | model | notes
    title: str
    tables: list[TableBlock] = field(default_factory=list)
    items: list[Cell] = field(default_factory=list)     # scalar/qualitative items (§4)
    missing: list[str] = field(default_factory=list)    # fields not disclosed
    notes: list[str] = field(default_factory=list)      # free-text caveats

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "title": self.title,
            "tables": [t.to_dict() for t in self.tables],
            "items": [c.to_dict() for c in self.items],
            "missing": self.missing,
            "notes": self.notes,
        }


@dataclass
class StatusLine:
    """A row of the Section-5 status/confidence summary table."""
    subsection: str
    field: str
    status: Status
    confidence: Confidence
    note: str = ""

    def to_dict(self) -> dict:
        return {
            "subsection": self.subsection,
            "field": self.field,
            "status": self.status.value,
            "confidence": self.confidence.value,
            "note": self.note,
        }


@dataclass
class FirmReport:
    firm_name: str
    source_file: str
    entity_note: str = ""                     # e.g. ring-fenced entity caveat
    reporting_date: str = ""
    page_count: int = 0
    business_model: list[Cell] = field(default_factory=list)
    comparability: list[str] = field(default_factory=list)
    sections: dict[str, Section] = field(default_factory=dict)
    status_lines: list[StatusLine] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "firm_name": self.firm_name,
            "source_file": self.source_file,
            "entity_note": self.entity_note,
            "reporting_date": self.reporting_date,
            "page_count": self.page_count,
            "business_model": [c.to_dict() for c in self.business_model],
            "comparability": self.comparability,
            "sections": {k: s.to_dict() for k, s in self.sections.items()},
            "status_lines": [s.to_dict() for s in self.status_lines],
        }
