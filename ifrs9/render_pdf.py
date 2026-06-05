"""Render one or more FirmReports into a single consolidated PDF (fpdf2).

Pure-Python, no system dependencies. Core fonts (Helvetica) cover £ and common
punctuation; text is sanitised to latin-1 to avoid encoding errors.
"""
from __future__ import annotations

from typing import Optional

from fpdf import FPDF

from .schema import FirmReport, Section, TableBlock, Cell

_REPL = {"—": "-", "–": "-", "−": "-", "•": "-",
         "‘": "'", "’": "'", "“": '"', "”": '"',
         "…": "...", "≤": "<=", "≥": ">=", " ": " ",
         "→": "->", " ": " ", "­": ""}


def _safe(s) -> str:
    s = "" if s is None else str(s)
    for k, v in _REPL.items():
        s = s.replace(k, v)
    return s.encode("latin-1", "replace").decode("latin-1")


def _fmt_cell(cell: Cell) -> str:
    v = cell.value
    if v is None:
        return "n/d"
    if isinstance(v, bool):
        return "Yes" if v else "-"
    if isinstance(v, (int, float)):
        if cell.unit == "%":
            return f"{v:,.2f}%"
        if float(v).is_integer():
            return f"{int(v):,}"
        return f"{v:,.2f}"
    return _safe(v)


class PDF(FPDF):
    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(150)
        self.cell(0, 6, _safe("IFRS 9 / ECL Peer Benchmarking Report"), align="R")
        self.ln(8)
        self.set_text_color(0)

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(150)
        self.cell(0, 8, f"Page {self.page_no()}", align="C")
        self.set_text_color(0)


def _mc(pdf, h, txt):
    """Safe full-width multi_cell: always start at the left margin and advance
    to the next line at the left margin afterwards."""
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(0, h, _safe(txt), new_x="LMARGIN", new_y="NEXT")


def _h1(pdf, t):
    pdf.set_font("Helvetica", "B", 15)
    pdf.set_text_color(20, 50, 90)
    _mc(pdf, 8, t)
    pdf.set_text_color(0)
    pdf.ln(1)


def _h2(pdf, t):
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_fill_color(43, 108, 176)
    pdf.set_text_color(255)
    pdf.set_x(pdf.l_margin)
    pdf.cell(0, 7, _safe(t), fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0)
    pdf.ln(1)


def _h3(pdf, t):
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(43, 58, 82)
    _mc(pdf, 5.5, t)
    pdf.set_text_color(0)


def _para(pdf, t, size=8.5, style=""):
    pdf.set_font("Helvetica", style, size)
    _mc(pdf, 4.6, t)
    pdf.ln(0.6)


def _note(pdf, t):
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(80, 90, 110)
    _mc(pdf, 4.3, "Note: " + t)
    pdf.set_text_color(0)
    pdf.ln(0.4)


def _table(pdf: PDF, tb: TableBlock):
    _h3(pdf, tb.title)
    if tb.citation:
        pdf.set_font("Helvetica", "I", 7.5)
        pdf.set_text_color(110)
        _mc(pdf, 4, "Source: " + tb.citation.human())
        pdf.set_text_color(0)
    ncol = len(tb.columns)
    if ncol == 0:
        return
    avail = pdf.w - pdf.l_margin - pdf.r_margin
    first_w = avail * (0.34 if ncol > 2 else 0.5)
    other_w = (avail - first_w) / max(1, ncol - 1)
    widths = [first_w] + [other_w] * (ncol - 1)

    pdf.set_font("Helvetica", "B", 7.5)
    pdf.set_fill_color(238, 243, 251)
    pdf.set_x(pdf.l_margin)
    for j, c in enumerate(tb.columns):
        pdf.cell(widths[j], 6, _safe(c)[:40], border=1, fill=True,
                 align="L" if j == 0 else "R")
    pdf.ln(6)
    pdf.set_font("Helvetica", "", 7.5)
    for row in tb.rows:
        # row height: keep simple single line
        for j, cell in enumerate(row):
            if j == 0:
                txt = _safe(cell.value)[:46]
            else:
                txt = _fmt_cell(cell)
                st = cell.status.value[:1] if cell.status else ""
                if txt != "n/d" and st in ("D", "P"):
                    txt = f"{txt} ({st})"
            pdf.cell(widths[j], 5.5, txt, border=1, align="L" if j == 0 else "R")
        pdf.ln(5.5)
    if tb.note:
        _note(pdf, tb.note)
    pdf.ln(1)


def _section(pdf: PDF, sec: Section):
    _h2(pdf, sec.title)
    for tb in sec.tables:
        _table(pdf, tb)
    for item in sec.items:
        pdf.set_font("Helvetica", "B", 8.5)
        val = _fmt_cell(item) if not isinstance(item.value, str) else _safe(item.value)
        if item.value is None:
            val = "NOT DISCLOSED"
        _mc(pdf, 4.6, item.label + ":")
        pdf.set_font("Helvetica", "", 8.5)
        _mc(pdf, 4.4, val)
        if item.citation:
            pdf.set_font("Helvetica", "I", 7.5)
            pdf.set_text_color(110)
            _mc(pdf, 4, "  [" + item.citation.human() + "]")
            pdf.set_text_color(0)
        pdf.ln(0.5)
    if sec.missing:
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(155, 28, 28)
        _mc(pdf, 4.4, "Not disclosed / could not be obtained: " + "; ".join(sec.missing))
        pdf.set_text_color(0)
    for n in sec.notes:
        _note(pdf, n)


def _status_table(pdf: PDF, report: FirmReport):
    if not report.status_lines:
        return
    _h2(pdf, "5) Notes - Disclosure Status & Confidence")
    avail = pdf.w - pdf.l_margin - pdf.r_margin
    widths = [avail * 0.34, avail * 0.40, avail * 0.14, avail * 0.12]
    heads = ["Subsection", "Field", "Status", "Confidence"]
    pdf.set_font("Helvetica", "B", 7.5)
    pdf.set_fill_color(238, 243, 251)
    pdf.set_x(pdf.l_margin)
    for j, h in enumerate(heads):
        pdf.cell(widths[j], 6, _safe(h), border=1, fill=True,
                 align="L" if j < 2 else "C")
    pdf.ln(6)
    for sl in report.status_lines:
        pdf.set_font("Helvetica", "", 7)
        pdf.set_x(pdf.l_margin)
        pdf.cell(widths[0], 5.2, _safe(sl.subsection)[:42], border=1)
        pdf.cell(widths[1], 5.2, _safe(sl.field)[:60], border=1)
        pdf.cell(widths[2], 5.2, _safe(sl.status.value.replace("_", " ")), border=1, align="C")
        pdf.cell(widths[3], 5.2, _safe(sl.confidence.value), border=1, align="C")
        pdf.ln(5.2)
        if sl.note:
            pdf.set_font("Helvetica", "I", 6.8)
            pdf.set_text_color(95, 105, 125)
            _mc(pdf, 3.8, "   " + sl.note)
            pdf.set_text_color(0)


def render_firm(pdf: PDF, report: FirmReport):
    pdf.add_page()
    _h1(pdf, report.firm_name)
    meta = f"Source: {report.source_file}  |  {report.page_count} pages"
    if report.reporting_date:
        meta += f"  |  As at {report.reporting_date}"
    _para(pdf, meta, 8, "I")
    if report.entity_note:
        _note(pdf, report.entity_note)
    if report.business_model:
        _h3(pdf, "Business model & comparability")
        _para(pdf, "Tags: " + "; ".join(c.label for c in report.business_model))
        for c in report.comparability:
            _para(pdf, c, 8)
    for key in ("core", "staging", "movement", "model"):
        sec = report.sections.get(key)
        if sec:
            _section(pdf, sec)
    _status_table(pdf, report)
    notes_sec = report.sections.get("notes")
    if notes_sec:
        for n in notes_sec.notes:
            _note(pdf, n)


def _cover(pdf: PDF, reports: list[FirmReport]):
    pdf.add_page()
    pdf.ln(20)
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(20, 50, 90)
    _mc(pdf, 12, "IFRS 9 / ECL Peer Benchmarking Report")
    pdf.set_text_color(0)
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 11)
    _mc(pdf, 6, f"{len(reports)} firm(s): " + ", ".join(r.firm_name for r in reports))
    pdf.ln(6)
    pdf.set_font("Helvetica", "", 9)
    _mc(pdf, 5,
        "This report is generated by deterministic, rules-based extraction from each "
        "firm's published annual report. Every figure is cited (printed page + table/"
        "section). Figures are EXACT (read from a labelled disclosure), PROXY (read from "
        "a near-equivalent label), or DERIVED (computed: coverage = ECL/gross, net = "
        "gross - ECL, or aggregated). Items not found are reported as NOT DISCLOSED and "
        "are never fabricated. Compare coverage ratios with care: portfolio mix, entity "
        "scope (group vs ring-fenced) and reporting unit (GBP m vs bn) differ across firms.")
    # comparability snapshot
    pdf.ln(6)
    _h3(pdf, "Headline coverage snapshot")
    avail = pdf.w - pdf.l_margin - pdf.r_margin
    widths = [avail * 0.34, avail * 0.22, avail * 0.22, avail * 0.22]
    pdf.set_font("Helvetica", "B", 8)
    pdf.set_fill_color(238, 243, 251)
    pdf.set_x(pdf.l_margin)
    for j, h in enumerate(["Firm", "Gross", "ECL", "Coverage %"]):
        pdf.cell(widths[j], 6, _safe(h), border=1, fill=True, align="L" if j == 0 else "R")
    pdf.ln(6)
    pdf.set_font("Helvetica", "", 8)
    for r in reports:
        g = e = cov = unit = None
        core = r.sections.get("core")
        if core and core.tables:
            for row in core.tables[0].rows:
                lab = str(row[0].value).lower()
                if "gross" in lab and len(row) > 1:
                    g, unit = row[1].value, row[1].unit
                elif "impairment" in lab and len(row) > 1:
                    e = row[1].value
                elif "coverage" in lab and len(row) > 1:
                    cov = row[1].value
        def f(x):
            if x is None:
                return "n/d"
            return f"{int(x):,}" if isinstance(x, (int, float)) and float(x).is_integer() else f"{x:,.2f}"
        pdf.cell(widths[0], 5.5, _safe(r.firm_name)[:40], border=1)
        pdf.cell(widths[1], 5.5, _safe(f"{f(g)} {unit or ''}"), border=1, align="R")
        pdf.cell(widths[2], 5.5, _safe(f"{f(e)} {unit or ''}"), border=1, align="R")
        pdf.cell(widths[3], 5.5, _safe(f"{cov:.2f}%" if isinstance(cov, (int, float)) else "n/d"),
                 border=1, align="R")
        pdf.ln(5.5)
    _note(pdf, "Gross/ECL units differ across firms (see each firm's section); do not "
               "compare absolute amounts across different units.")


def render_consolidated_pdf(reports: list[FirmReport], out_path: str):
    pdf = PDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_title("IFRS 9 / ECL Peer Benchmarking Report")
    _cover(pdf, reports)
    for r in reports:
        render_firm(pdf, r)
    pdf.output(out_path)
    return out_path
