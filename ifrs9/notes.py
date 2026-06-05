"""Section 5 - Notes: disclosure-status + confidence roll-up across sections."""
from __future__ import annotations

from collections import Counter

from .schema import (FirmReport, Section, StatusLine, Status, Confidence, Cell)

SUBSECTION_TITLES = {
    "core": "1. Core ECL / coverage",
    "staging": "2. Staging table",
    "movement": "3. Movement table",
    "model": "4. Model design",
}


def _dominant_status(cells: list[Cell]) -> tuple[Status, Confidence]:
    data = [c for c in cells if c.citation is not None or c.value not in (None, "")]
    if not data:
        return Status.NOT_DISCLOSED, Confidence.LOW
    statuses = Counter(c.status for c in data)
    confs = Counter(c.confidence for c in data)
    # status: worst-of among EXACT>PROXY>DERIVED>NOT_DISCLOSED present (report most informative present)
    for st in (Status.EXACT, Status.PROXY, Status.DERIVED, Status.NOT_DISCLOSED):
        if statuses.get(st):
            status = st
            break
    for cf in (Confidence.HIGH, Confidence.MEDIUM, Confidence.LOW):
        if confs.get(cf):
            conf = cf
            break
    return status, conf


def _section_cells(sec: Section) -> list[Cell]:
    cells: list[Cell] = []
    for tb in sec.tables:
        for row in tb.rows:
            cells.extend(c for c in row if c.unit is not None or isinstance(c.value, (int, float)))
    cells.extend(sec.items)
    return cells


def build_notes(report: FirmReport) -> Section:
    notes_sec = Section(key="notes", title="5) Notes — Disclosure Status & Confidence")
    for key in ("core", "staging", "movement", "model"):
        sec = report.sections.get(key)
        if sec is None:
            continue
        cells = _section_cells(sec)
        status, conf = _dominant_status(cells)
        note_txt = " ".join(sec.notes)[:300]
        report.status_lines.append(StatusLine(
            subsection=SUBSECTION_TITLES.get(key, key),
            field="(section overall)",
            status=status, confidence=conf,
            note=note_txt))
        # explicit per-section missing items
        if sec.missing:
            report.status_lines.append(StatusLine(
                subsection=SUBSECTION_TITLES.get(key, key),
                field="NOT DISCLOSED / could not be obtained",
                status=Status.NOT_DISCLOSED, confidence=Confidence.HIGH,
                note="; ".join(sec.missing)))
    notes_sec.notes.append(
        "Status legend: EXACT = read directly from a labelled disclosure; "
        "PROXY = read from a near-equivalent label (note explains); "
        "DERIVED = computed (coverage, net = gross − ECL, aggregation); "
        "NOT DISCLOSED = not found in the report (never fabricated).")
    return notes_sec
