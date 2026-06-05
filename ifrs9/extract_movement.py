"""Section 3 - Impairment (ECL) movement / reconciliation by stage.

Firms present the rollforward very differently (Barclays: one per product;
NatWest: a single ECL flow statement; Santander: a reconciliation). We map each
firm's own movement rows onto a simplified comparable bridge:

    Opening -> Transfers between stages -> Charge / (release) -> Write-offs -> Closing

Mapping uses the synonym groups in config.MOVEMENT_ROWS. Lines that match none
of the canonical groups are NOT invented away - they are listed in the notes so
the mapping stays transparent. When a firm splits the rollforward across several
tables (per product), matched canonical rows are summed per stage (DERIVED).
"""
from __future__ import annotations

from typing import Optional

from .config import MOVEMENT_ROWS, normalise
from .extract_common import cite, tables_for_pages
from .schema import Cell, Status, Confidence, Section, TableBlock
from .tables import Table, map_stage_columns


CANON_ORDER = [("opening", "Opening (at 1 January)"),
               ("transfers", "Transfers between stages"),
               ("charge", "Charge / (release) to income statement"),
               ("fx_other", "Other movements (FX / business activity / disposals)"),
               ("writeoff", "Write-offs"),
               ("closing", "Closing (at 31 December)")]


def _canon_of(label: str) -> Optional[str]:
    lab = normalise(label)
    if not lab:
        return None
    for canon, syns in MOVEMENT_ROWS.items():
        if any(normalise(s) in lab for s in syns):
            return canon
    return None


def _is_ecl_movement_table(table: Table) -> bool:
    """Heuristic: a movement table has opening AND closing rows."""
    canons = {_canon_of(r.label) for r in table.rows}
    return "opening" in canons and "closing" in canons


def _is_credit_reconciliation_page(text: str) -> bool:
    """Only treat a page as an ECL rollforward if it is clearly the credit-risk
    reconciliation (avoids PP&E / hedge / other balance-sheet movement tables
    that also have opening/closing lines)."""
    low = normalise(text)
    if "transfers from stage" in low or "transfers to stage" in low:
        return True
    has_recon = "reconciliation" in low or "movement in" in low or "movements in" in low
    has_credit = any(k in low for k in ("expected credit loss", "impairment allowance",
                                        "loss allowance", "ecl"))
    return has_recon and has_credit


def _stage_values(table: Table, row, cols: dict) -> dict:
    nums = row.nums()

    def v(idx):
        return nums[idx] if (idx is not None and 0 <= idx < len(nums)) else None
    s1 = v(cols.get("stage1"))
    s3x = v(cols.get("stage3"))
    poci = v(cols.get("poci"))
    s3 = (s3x or 0.0) + (poci or 0.0) if (s3x is not None or poci is not None) else None
    tot = v(cols.get("total"))
    s2 = None
    if tot is not None and s1 is not None and s3 is not None:
        s2 = round(tot - s1 - s3, 3)
    return {"Stage 1": s1, "Stage 2": s2, "Stage 3": s3, "Total": tot}


def extract_movement(doc, pages: list[int], expected_total_ecl: Optional[float] = None) -> Section:
    sec = Section(key="movement", title="3) Impairment Movement Table")
    # Restrict to pages that are clearly credit-risk reconciliations.
    recon_pages = [i for i in pages if _is_credit_reconciliation_page(doc.page_text(i))]
    cand = tables_for_pages(doc, recon_pages)
    mov_tables = [(i, t) for i, t in cand if _is_ecl_movement_table(t)]
    if not mov_tables:
        sec.missing = ["opening ECL", "charge/release", "write-offs", "closing ECL"]
        sec.notes.append("No ECL movement/reconciliation table with clear "
                         "opening and closing balances could be located.")
        return sec

    # Aggregate matched canonical rows across all movement tables, per stage.
    agg: dict[str, dict[str, float]] = {}
    contributing_pages: set[int] = set()
    unmatched: set[str] = set()
    n_tables = 0
    for pidx, t in mov_tables:
        cols = map_stage_columns(doc.page_words(pidx), t)
        if cols.get("total") is None and cols.get("stage1") is None:
            continue
        n_tables += 1
        contributing_pages.add(pidx)
        for r in t.rows:
            canon = _canon_of(r.label)
            if canon is None:
                if any(ch.isdigit() for ch in r.label) is False and r.label.strip():
                    unmatched.add(r.label.strip()[:48])
                continue
            sv = _stage_values(t, r, cols)
            bucket = agg.setdefault(canon, {})
            for stage, val in sv.items():
                if val is None:
                    continue
                bucket[stage] = round(bucket.get(stage, 0.0) + val, 3)

    if not agg:
        sec.missing = ["opening ECL", "charge/release", "write-offs", "closing ECL"]
        sec.notes.append("Movement rows could not be mapped to stages.")
        return sec

    # Unit-agnostic sanity check: an ECL allowance does not change by orders of
    # magnitude year-on-year, so opening and closing totals should be the same
    # order of magnitude. This catches garbage aggregation (e.g. summing
    # unrelated balance-sheet movement tables) without depending on units.
    op = agg.get("opening", {}).get("Total")
    cl = agg.get("closing", {}).get("Total")
    if op and cl and op > 0:
        ratio = cl / op
        if ratio < 0.2 or ratio > 5.0:
            sec.missing = ["opening ECL", "charge/release", "write-offs", "closing ECL"]
            sec.notes.append(
                "ECL reconciliation tables were found (pp. "
                f"{', '.join(str(doc.printed(p) or p+1) for p in sorted(contributing_pages))}) "
                "but could not be auto-aggregated into a reliable bridge for this "
                "firm's layout. Refer to those pages for the full reconciliation.")
            return sec

    # Drop per-stage values that don't reconcile to the row Total (e.g. when a
    # source table interleaves gross and ECL columns). Keep the Total column.
    for canon, d in agg.items():
        s1, s2, s3, tot = d.get("Stage 1"), d.get("Stage 2"), d.get("Stage 3"), d.get("Total")
        if tot is not None and None not in (s1, s2, s3):
            if abs((s1 + s2 + s3) - tot) > max(2.0, 0.05 * abs(tot)):
                for st in ("Stage 1", "Stage 2", "Stage 3"):
                    d.pop(st, None)

    aggregated = n_tables > 1
    unit = mov_tables[0][1].unit
    cite_page = sorted(contributing_pages)[0] if contributing_pages else mov_tables[0][0]
    src = "ECL movement / reconciliation by stage"
    block = TableBlock(
        title="Impairment movement bridge (by stage)",
        columns=["Movement", f"Stage 1 ({unit})", f"Stage 2 ({unit})",
                 f"Stage 3 ({unit})", f"Total ({unit})"],
        citation=cite(doc, cite_page, src))
    status = Status.DERIVED if aggregated else Status.EXACT
    emitted = set()
    for canon, name in CANON_ORDER:
        if canon not in agg:
            continue
        emitted.add(canon)
        d = agg[canon]
        row_cells = [Cell(name, name)]
        for stage in ("Stage 1", "Stage 2", "Stage 3", "Total"):
            val = d.get(stage)
            row_cells.append(Cell(stage.lower(), val, unit,
                                  status if val is not None else Status.NOT_DISCLOSED,
                                  Confidence.MEDIUM if val is not None else Confidence.LOW,
                                  cite(doc, cite_page, src, name)))
        block.rows.append(row_cells)

    note_bits = [f"All figures in {unit}." if unit else ""]
    if aggregated:
        note_bits.append(
            f"Firm presents the rollforward across {n_tables} tables "
            f"(e.g. per product); matched lines are summed per stage (DERIVED). "
            "Stage 2 derived as Total − Stage 1 − Stage 3 (incl. POCI).")
    else:
        note_bits.append("Stage 2 derived as Total − Stage 1 − Stage 3 (incl. POCI).")
    block.note = " ".join(b for b in note_bits if b)
    sec.tables.append(block)

    for canon, name in CANON_ORDER:
        if canon not in emitted:
            sec.missing.append(name)
    if unmatched:
        sec.notes.append(
            "Source movement lines not mapped to the simplified bridge (kept "
            "transparent, not discarded): " + "; ".join(sorted(unmatched)[:10]) +
            (" ..." if len(unmatched) > 10 else "") + ".")
    return sec
