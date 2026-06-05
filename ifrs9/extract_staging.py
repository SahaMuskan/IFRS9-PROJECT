"""Section 2 - IFRS 9 staging table (Stage 1 / 2 / 3 / Total).

Reuses the loans-and-advances table found for Section 1. Columns are mapped to
stages by header position (see tables.map_stage_columns). Stage 1, Stage 3 and
POCI are read directly; Stage 2 is derived as Total - Stage1 - (Stage3 + POCI),
which is robust to firms that split Stage 2 into sub-columns (e.g. Barclays:
not-past-due / <=30d / >30d). Stage 3 is reported including POCI with a note.
"""
from __future__ import annotations

import re
from typing import Optional

from .config import normalise
from .extract_common import cite, tables_for_pages, get_core_totals
from .extract_core import select_core_table, measure_total_rows
from .schema import Cell, Status, Confidence, Section, TableBlock
from .tables import map_stage_columns, Table, Row


def _val(nums, idx) -> Optional[float]:
    if idx is None or idx < 0 or idx >= len(nums):
        return None
    return nums[idx]


def _stage_row(r: Row) -> tuple[Optional[int], Optional[float]]:
    """If `r` is a 'Stage N' row, return (stage_index, total-across-row).
    Handles both 'Stage 1' in the label and 'Stage' + a '1' in the first cell."""
    lab = normalise(r.label)
    if "stage" not in lab:
        return None, None
    if not re.match(r"^[–—\-•\s]*stage\b", lab):
        return None, None
    nums = [v for v in r.nums() if v is not None]
    m = re.search(r"stage\s*([123])", lab)
    if m:
        return int(m.group(1)), (nums[-1] if nums else None)
    if nums and nums[0] in (1, 2, 3):
        return int(nums[0]), (nums[-1] if len(nums) > 1 else None)
    return None, None


_ANCHOR = "loans and advances to customers"
_EXCLUDE = ("of which", "off-balance", "off–balance", "off balance",
            "commitment", "to banks", "mortgages:")


def _stage_as_rows(doc, pages: list[int]):
    """Generic gross staging: find 'Stage N' rows under the primary 'loans and
    advances to customers' line, with the row Total in the last column. Returns
    (pdf_index, unit, {stage: total}, la_total) or None."""
    best = None
    for pidx, t in tables_for_pages(doc, pages):
        rowtext = normalise(" ".join(r.label for r in t.rows))
        # skip ECL/coverage-oriented tables (their last column is a ratio/allowance)
        if "ecl on balance" in rowtext or "coverage" in normalise(t.caption):
            continue
        in_primary = False
        stages: dict[int, float] = {}
        la_total = None
        for r in t.rows:
            lab = normalise(r.label)
            if _ANCHOR in lab and not any(x in lab for x in _EXCLUDE):
                in_primary = True
                nums = [v for v in r.nums() if v is not None]
                la_total = nums[-1] if nums else la_total
                continue
            if any(x in lab for x in _EXCLUDE):
                in_primary = False
            sidx, tot = _stage_row(r)
            if sidx and in_primary and tot is not None and tot > 0:
                if la_total is None or tot <= la_total * 1.2:
                    stages.setdefault(sidx, tot)
        if len(stages) >= 2 and la_total:
            score = len(stages)
            if best is None or score > best[-1]:
                best = (pidx, t.unit, stages, la_total, score)
    return best[:4] if best else None


def extract_staging(doc, pages: list[int], preselected=None, core_section=None) -> Section:
    sec = Section(key="staging", title="2) Staging Table (IFRS 9)")
    sel = preselected or select_core_table(doc, pages)
    if sel is None:
        return _staging_fallback(doc, pages, core_section, sec)
    pidx, table = sel
    unit = table.unit
    src = "Loans and advances at amortised cost — by stage"
    cols = map_stage_columns(doc.page_words(pidx), table)
    rows = measure_total_rows(table)

    if cols.get("stage1") is None or cols.get("total") is None or not rows:
        sec.missing = ["Stage 1/2/3 breakdown"]
        sec.notes.append("Stage columns could not be mapped from the table header; "
                         "staging breakdown NOT reliably extractable.")
        return sec

    # Build per-stage gross/ECL/net from the gross/ecl/net total rows.
    measures = {}
    for meas in ("gross", "ecl", "net"):
        r = rows.get(meas)
        nums = r.nums() if r else []
        s1 = _val(nums, cols.get("stage1"))
        s3x = _val(nums, cols.get("stage3"))
        poci = _val(nums, cols.get("poci"))
        s3 = None
        if s3x is not None or poci is not None:
            s3 = (s3x or 0.0) + (poci or 0.0)
        tot = _val(nums, cols.get("total"))
        measures[meas] = {"stage1": s1, "stage3": s3, "total": tot, "poci": poci}

    # Total ECL may be blank in the Total column -> derive from gross & net totals.
    ecl_total_derived = False
    if measures["ecl"]["total"] is None and measures["gross"]["total"] is not None \
            and measures["net"]["total"] is not None:
        measures["ecl"]["total"] = round(
            measures["gross"]["total"] - measures["net"]["total"], 3)
        ecl_total_derived = True
    # Derive Stage 2 for each measure = Total - Stage1 - Stage3(incl POCI)
    derived_s2 = {}
    for meas in ("gross", "ecl", "net"):
        d = measures[meas]
        if d["total"] is not None and d["stage1"] is not None and d["stage3"] is not None:
            derived_s2[meas] = round(d["total"] - d["stage1"] - d["stage3"], 3)
        else:
            derived_s2[meas] = None

    def cov(e, g) -> Optional[float]:
        return round(100.0 * e / g, 2) if (e is not None and g) else None

    stage_defs = [
        ("Stage 1", "stage1", False),
        ("Stage 2", "stage2", True),
        ("Stage 3 (incl. POCI)", "stage3", False),
        ("Total", "total", False),
    ]
    block = TableBlock(
        title="Staging (gross / ECL / net / coverage)",
        columns=["Stage", f"Gross ({unit})", f"ECL ({unit})", f"Net ({unit})",
                 "Coverage %"],
        citation=cite(doc, pidx, src))

    any_row = False
    for name, key, is_s2 in stage_defs:
        if is_s2:
            g = derived_s2["gross"]; e = derived_s2["ecl"]; n = derived_s2["net"]
            st = Status.DERIVED
        else:
            g = measures["gross"][key]; e = measures["ecl"][key]; n = measures["net"][key]
            st = Status.EXACT
        # derive net if missing
        n_derived = False
        if n is None and g is not None and e is not None:
            n = round(g - e, 3); n_derived = True
        e_derived = False
        if e is None and g is not None and n is not None:
            e = round(g - n, 3); e_derived = True
        if g is None and e is None and n is None:
            continue
        any_row = True
        block.rows.append([
            Cell(name, name),
            Cell("gross", g, unit, st, Confidence.HIGH if g is not None else Confidence.LOW,
                 cite(doc, pidx, src, name)),
            Cell("ecl", e, unit,
                 Status.DERIVED if (is_s2 or e_derived or
                                    (key == "total" and ecl_total_derived))
                 else Status.EXACT,
                 Confidence.HIGH if e is not None else Confidence.LOW,
                 cite(doc, pidx, src, name)),
            Cell("net", n, unit, Status.DERIVED if (is_s2 or n_derived) else Status.EXACT,
                 Confidence.HIGH if n is not None else Confidence.LOW,
                 cite(doc, pidx, src, name)),
            Cell("cov", cov(e, g), "%", Status.DERIVED,
                 Confidence.HIGH if cov(e, g) is not None else Confidence.LOW,
                 cite(doc, pidx, src, name)),
        ])

    if not any_row:
        sec.missing = ["Stage 1/2/3 breakdown"]
        sec.notes.append("Stage rows could not be extracted from the table.")
        return sec

    block.note = (
        f"All figures in {unit}. " if unit else "") + (
        "Stage 2 is derived as Total − Stage 1 − Stage 3; Stage 3 includes POCI. "
        "Net and stage coverage are derived (coverage = ECL / gross).")
    sec.tables.append(block)
    if cols.get("poci") is not None:
        sec.notes.append("Source splits Stage 3 into excluding-POCI and POCI; "
                         "combined here into a single Stage 3 (incl. POCI) figure.")
    return sec


def _staging_fallback(doc, pages: list[int], core_section, sec: Section) -> Section:
    """Generic staging when the Barclays-style block table is absent: read
    gross exposure by stage from 'Stage N' rows, and take total ECL/coverage
    from the already-extracted core section."""
    trip = _stage_as_rows(doc, pages)
    if trip is None:
        sec.missing = ["Stage 1/2/3 gross", "Stage 1/2/3 ECL", "Stage 1/2/3 net",
                       "stage coverage ratios"]
        sec.notes.append("No stage-level loans-and-advances breakdown could be "
                         "located in a parseable form.")
        return sec
    pidx, unit, stages, la_total = trip
    g_unit, e_total, n_unit, core_unit = get_core_totals(core_section) if core_section else (None, None, None, None)
    unit = unit or core_unit
    src = "Loans and advances to customers — by stage"

    block = TableBlock(
        title="Staging — exposure by stage (gross)",
        columns=["Stage", f"Gross ({unit})", f"ECL ({unit})", f"Net ({unit})",
                 "Coverage %"],
        citation=cite(doc, pidx, src))
    names = {1: "Stage 1", 2: "Stage 2", 3: "Stage 3"}
    for sidx in (1, 2, 3):
        gv = stages.get(sidx)
        if gv is None:
            continue
        block.rows.append([
            Cell(names[sidx], names[sidx]),
            Cell("gross", gv, unit, Status.EXACT, Confidence.HIGH, cite(doc, pidx, src, names[sidx])),
            Cell("ecl", None, unit, Status.NOT_DISCLOSED, Confidence.LOW, None),
            Cell("net", None, unit, Status.NOT_DISCLOSED, Confidence.LOW, None),
            Cell("cov", None, "%", Status.NOT_DISCLOSED, Confidence.LOW, None),
        ])
    # Total row: gross from stage table; ECL/coverage from core section
    cov = round(100.0 * e_total / la_total, 2) if (e_total is not None and la_total) else None
    net_t = round(la_total - e_total, 3) if (e_total is not None and la_total is not None) else None
    block.rows.append([
        Cell("Total", "Total"),
        Cell("gross", la_total, unit, Status.EXACT, Confidence.HIGH, cite(doc, pidx, src, "Total")),
        Cell("ecl", e_total, unit, Status.EXACT if e_total is not None else Status.NOT_DISCLOSED,
             Confidence.HIGH if e_total is not None else Confidence.LOW, None,
             "Total ECL from core coverage section." if e_total is not None else ""),
        Cell("net", net_t, unit, Status.DERIVED if net_t is not None else Status.NOT_DISCLOSED,
             Confidence.HIGH if net_t is not None else Confidence.LOW, None),
        Cell("cov", cov, "%", Status.DERIVED if cov is not None else Status.NOT_DISCLOSED,
             Confidence.HIGH if cov is not None else Confidence.LOW, None),
    ])
    block.note = ((f"All figures in {unit}. " if unit else "") +
                  "Gross exposure by stage is read from the disclosed Stage 1/2/3 lines; "
                  "stage-level ECL/net/coverage are not tabulated in a parseable form for "
                  "this firm, so only the total ECL/coverage (from the core section) is shown.")
    sec.tables.append(block)
    sec.missing.append("stage-level ECL / net / coverage (only total disclosed parseably)")
    return sec
