"""Orchestrate one PDF -> FirmReport."""
from __future__ import annotations

import os
import re

from .pdfdoc import PdfDocument
from .locate import ranked_pages
from .schema import FirmReport
from .extract_core import extract_core, select_core_table
from .extract_staging import extract_staging
from .extract_movement import extract_movement
from .extract_model import extract_model
from .business_model import determine_business_model
from .notes import build_notes


def _firm_name_from_file(path: str) -> str:
    base = os.path.splitext(os.path.basename(path))[0]
    # split camelCase / letter-digit runs ("SantanderUKplc2025" -> "Santander UK plc 2025")
    base = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", base)
    base = re.sub(r"(?<=[A-Za-z])(?=\d)", " ", base)
    base = base.replace("_", " ").replace("-", " ")
    base = re.sub(r"(?i)\bannual\s*report\b", "", base)
    base = re.sub(r"\b20\d{2}\b", "", base)
    base = re.sub(r"\s+", " ", base).strip()
    # tidy common tokens
    base = re.sub(r"(?i)\bplc\b", "plc", base)
    base = re.sub(r"(?i)\buk\b", "UK", base)
    return base or os.path.basename(path)


def _core_total_ecl(core_section) -> float | None:
    """Pull the loans-&-advances total ECL from the core section (for validating
    the movement bridge)."""
    for tb in core_section.tables:
        if "coverage" not in tb.title.lower():
            continue
        for row in tb.rows:
            if row and "impairment allowance" in str(row[0].value).lower():
                # column 1 = loans & advances leg
                if len(row) > 1 and isinstance(row[1].value, (int, float)):
                    return float(row[1].value)
    return None


def _detect_reporting_date(doc: PdfDocument, pages: list[int]) -> str:
    for i in pages[:8]:
        m = re.search(r"(?:as at\s+)?(31 December 20\d{2}|\d{1,2} \w+ 20\d{2})",
                      doc.page_text(i), re.IGNORECASE)
        if m:
            return m.group(1)
    return ""


def _detect_entity_note(doc: PdfDocument, pages: list[int]) -> str:
    for i in pages[:20]:
        low = doc.page_text(i).lower()
        if "ring-fenced" in low or "ring fenced" in low:
            return ("Figures relate to the ring-fenced entity as reported in this "
                    "document; confirm scope vs the wider group when benchmarking.")
    return ""


def run_pipeline(path: str, firm_name: str | None = None) -> FirmReport:
    doc = PdfDocument(path)
    try:
        report = FirmReport(
            firm_name=firm_name or _firm_name_from_file(path),
            source_file=os.path.basename(path),
            page_count=doc.num_pages,
        )

        core_pages = ranked_pages(doc, "core", top_n=20)
        staging_ranked = ranked_pages(doc, "staging", top_n=20)
        staging_pages = list(dict.fromkeys(core_pages + staging_ranked))
        movement_pages = ranked_pages(doc, "movement", top_n=25)
        model_pages = ranked_pages(doc, "model", top_n=30)

        report.reporting_date = _detect_reporting_date(doc, core_pages or list(range(8)))
        report.entity_note = _detect_entity_note(doc, list(range(min(20, doc.num_pages))))

        sel = select_core_table(doc, core_pages)
        report.sections["core"] = extract_core(doc, core_pages, preselected=sel)
        report.sections["staging"] = extract_staging(
            doc, staging_pages, preselected=sel, core_section=report.sections["core"])
        expected_ecl = _core_total_ecl(report.sections["core"])
        report.sections["movement"] = extract_movement(doc, movement_pages,
                                                        expected_total_ecl=expected_ecl)
        report.sections["model"] = extract_model(doc, model_pages)

        scan = sorted(set((core_pages + model_pages)[:40] +
                          list(range(min(30, doc.num_pages)))))
        bm, comp = determine_business_model(doc, scan)
        report.business_model = bm
        report.comparability = comp

        report.sections["notes"] = build_notes(report)
        return report
    finally:
        doc.close()
