"""Render a FirmReport (or a single Section) to HTML.

Used by the CLI verification output and by the Flask web app (per-section
fragments). Pure string building, no template engine dependency.
"""
from __future__ import annotations

import html
from typing import Optional

from .schema import FirmReport, Section, TableBlock, Cell, Status

_STATUS_CLASS = {
    "EXACT": "st-exact", "PROXY": "st-proxy",
    "DERIVED": "st-derived", "NOT_DISCLOSED": "st-nd",
}

CSS = """
body{font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;margin:0;color:#1a2230;background:#f4f6fa}
.wrap{max-width:1080px;margin:0 auto;padding:24px}
h1{font-size:24px;margin:0 0 4px} h2{font-size:19px;margin:26px 0 8px;border-bottom:2px solid #2b6cb0;padding-bottom:4px}
h3{font-size:15px;margin:16px 0 6px;color:#2b3a52}
.meta{color:#5a6b85;font-size:13px;margin-bottom:8px}
table{border-collapse:collapse;width:100%;margin:8px 0 6px;font-size:13px;background:#fff}
th,td{border:1px solid #d6deea;padding:6px 9px;text-align:right}
th{background:#eef3fb;text-align:right} td:first-child,th:first-child{text-align:left}
.num{font-variant-numeric:tabular-nums}
.badge{font-size:10px;padding:1px 6px;border-radius:9px;margin-left:4px;white-space:nowrap}
.st-exact{background:#def7ec;color:#03543f} .st-proxy{background:#fef3c7;color:#92400e}
.st-derived{background:#e0e7ff;color:#3730a3} .st-nd{background:#fde2e1;color:#9b1c1c}
.cite{color:#6b7a93;font-size:11px}
.note{background:#f8fafc;border-left:3px solid #2b6cb0;padding:7px 11px;margin:8px 0;font-size:12.5px;color:#33415c}
.missing{background:#fff5f5;border-left:3px solid #e53e3e;padding:7px 11px;margin:8px 0;font-size:12.5px}
.item{margin:8px 0;font-size:13px} .item .lab{font-weight:600;color:#2b3a52}
.snippet{display:block;color:#33415c;margin-top:2px;font-style:italic}
.tag{display:inline-block;background:#e6f0fb;color:#1a4971;border-radius:6px;padding:2px 8px;margin:2px;font-size:12px}
.legend{font-size:11.5px;color:#5a6b85}
"""


def _fmt(cell: Cell) -> str:
    v = cell.value
    if v is None:
        return "<span class='st-nd badge'>n/d</span>"
    if isinstance(v, bool):
        return "✓" if v else "—"
    if isinstance(v, (int, float)):
        if cell.unit == "%":
            return f"{v:,.2f}%"
        if float(v).is_integer():
            return f"{int(v):,}"
        return f"{v:,.2f}"
    return html.escape(str(v))


def _badge(cell: Cell) -> str:
    cls = _STATUS_CLASS.get(cell.status.value, "")
    return f"<span class='badge {cls}'>{cell.status.value.replace('_',' ')}</span>"


def _cite(cell: Cell) -> str:
    if cell.citation is None:
        return ""
    return f"<div class='cite'>{html.escape(cell.citation.human())}</div>"


def render_table(tb: TableBlock) -> str:
    out = [f"<h3>{html.escape(tb.title)}</h3>"]
    if tb.citation:
        out.append(f"<div class='cite'>Source: {html.escape(tb.citation.human())}</div>")
    out.append("<table><tr>" + "".join(f"<th>{html.escape(c)}</th>" for c in tb.columns) + "</tr>")
    for row in tb.rows:
        cells = []
        for j, cell in enumerate(row):
            if j == 0:
                cells.append(f"<td>{html.escape(str(cell.value))}</td>")
            else:
                cells.append(f"<td class='num'>{_fmt(cell)} {_badge(cell)}</td>")
        out.append("<tr>" + "".join(cells) + "</tr>")
    out.append("</table>")
    if tb.note:
        out.append(f"<div class='note'>{html.escape(tb.note)}</div>")
    return "".join(out)


def render_section(sec: Section) -> str:
    out = [f"<h2>{html.escape(sec.title)}</h2>"]
    for tb in sec.tables:
        out.append(render_table(tb))
    for item in sec.items:
        badge = _badge(item)
        val = _fmt(item) if not isinstance(item.value, str) else html.escape(item.value)
        if item.value is None:
            val = "<span class='st-nd badge'>NOT DISCLOSED</span>"
        out.append(f"<div class='item'><span class='lab'>{html.escape(item.label)}:</span> "
                   f"{badge}<span class='snippet'>{val}</span>{_cite(item)}</div>")
    if sec.missing:
        out.append("<div class='missing'><b>Not disclosed / could not be obtained:</b> "
                   + html.escape("; ".join(sec.missing)) + "</div>")
    for n in sec.notes:
        out.append(f"<div class='note'>{html.escape(n)}</div>")
    return "".join(out)


def render_status_table(report: FirmReport) -> str:
    if not report.status_lines:
        return ""
    out = ["<table><tr><th>Subsection</th><th>Field</th><th>Status</th>"
           "<th>Confidence</th><th>Note</th></tr>"]
    for sl in report.status_lines:
        cls = _STATUS_CLASS.get(sl.status.value, "")
        out.append(
            f"<tr><td>{html.escape(sl.subsection)}</td><td>{html.escape(sl.field)}</td>"
            f"<td><span class='badge {cls}'>{sl.status.value.replace('_',' ')}</span></td>"
            f"<td>{sl.confidence.value}</td><td style='text-align:left'>{html.escape(sl.note)}</td></tr>")
    out.append("</table>")
    return "".join(out)


def render_report_body(report: FirmReport) -> str:
    out = [f"<h1>{html.escape(report.firm_name)}</h1>"]
    meta = f"Source: {html.escape(report.source_file)} · {report.page_count} pages"
    if report.reporting_date:
        meta += f" · As at {html.escape(report.reporting_date)}"
    out.append(f"<div class='meta'>{meta}</div>")
    if report.entity_note:
        out.append(f"<div class='note'>{html.escape(report.entity_note)}</div>")
    if report.business_model:
        out.append("<h2>Business model & comparability</h2>")
        out.append("".join(f"<span class='tag'>{html.escape(c.label)}</span>"
                           for c in report.business_model))
        for c in report.comparability:
            out.append(f"<div class='note'>{html.escape(c)}</div>")
    for key in ("core", "staging", "movement", "model"):
        sec = report.sections.get(key)
        if sec:
            out.append(render_section(sec))
    out.append("<h2>5) Notes — Disclosure Status & Confidence</h2>")
    out.append(render_status_table(report))
    notes_sec = report.sections.get("notes")
    if notes_sec:
        for n in notes_sec.notes:
            out.append(f"<div class='note legend'>{html.escape(n)}</div>")
    return "".join(out)


def render_report_html(report: FirmReport) -> str:
    return (f"<!doctype html><html><head><meta charset='utf-8'>"
            f"<title>IFRS 9 — {html.escape(report.firm_name)}</title>"
            f"<style>{CSS}</style></head><body><div class='wrap'>"
            f"{render_report_body(report)}</div></body></html>")
