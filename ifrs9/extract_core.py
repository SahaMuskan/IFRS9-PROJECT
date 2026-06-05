"""Section 1 - Core ECL / coverage table.

Strategy: locate the loans-and-advances / amortised-cost table, then walk its
rows tracking the current *measure* (gross / ECL / net) from block-header rows
("Gross exposure", "Impairment allowance", "Net exposure"). For each labelled
row read the rightmost (Total-across-stages) column. Coverage is derived
(ECL/gross); any missing leg of gross/ECL/net is derived from the other two and
flagged DERIVED. Nothing is invented: if the table is not found the whole
section is reported NOT_DISCLOSED.
"""
from __future__ import annotations

from typing import Optional

from .config import (normalise, GROSS_SYNONYMS, ECL_SYNONYMS, NET_SYNONYMS,
                     NET_BEFORE_ECL_SYNONYMS, GROSS_PROXY_LABELS)
from .extract_common import cite, tables_for_pages, label_is
from .schema import (Cell, Status, Confidence, Section, TableBlock)
from .tables import Table, Row


GROSS_HEADER = ["gross exposure", "gross carrying amount", "gross receivables", "gross loans"]
ECL_HEADER = ["impairment allowance", "expected credit loss", "loss allowance",
              "ecl allowance", "allowance for impairment", "impairment provisions"]
NET_HEADER = ["net exposure", "net carrying amount", "net receivables", "net loans"]

_SKIP_ROW = ["gross", "impairment", "net exposure", "expected credit", "loss allowance"]


def _total_col(table: Table) -> int:
    return len(table.columns) - 1


def _row_total_value(table: Table, row: Row) -> Optional[float]:
    """Value in the rightmost (Total-across-stages) column.

    We deliberately do NOT fall back to the last populated cell: when the Total
    column is blank (some firms leave the grand-total ECL cell empty) we want
    None so the figure is *derived* from the other legs, not mis-read from a
    stage cell.
    """
    tc = _total_col(table)
    nums = row.nums()
    if 0 <= tc < len(nums) and nums[tc] is not None:
        return nums[tc]
    return None


def _measure_of(label: str) -> Optional[str]:
    lab = normalise(label)
    if not lab:
        return None
    if any(h in lab for h in GROSS_HEADER) or lab == "gross":
        return "gross"
    if any(h in lab for h in ECL_HEADER):
        return "ecl"
    if any(h in lab for h in NET_HEADER) or lab == "net":
        return "net"
    return None


def _score_core_table(table: Table) -> int:
    measures = set()
    has_total = False
    for r in table.rows:
        m = _measure_of(r.label)
        if m:
            measures.add(m)
        if label_is(r.label, ["total"]) and any(
                normalise(s) in normalise(r.label) for s in GROSS_SYNONYMS):
            has_total = True
    return len(measures) + (2 if has_total else 0)


def _is_product_row(label: str) -> bool:
    lab = normalise(label)
    if not lab:
        return False
    if any(h == lab or lab.startswith(h) for h in _SKIP_ROW):
        return False
    if "£m" in lab or "£bn" in lab:
        return False
    return True


def select_core_table(doc, pages: list[int]):
    """Pick the best loans-and-advances / amortised-cost table across pages.
    Returns (pdf_index, Table) or None. Shared by core + staging extractors."""
    best = None
    best_score = 0
    for idx, t in tables_for_pages(doc, pages):
        s = _score_core_table(t)
        if s > best_score:
            best_score, best = s, (idx, t)
    return best if (best and best_score >= 3) else None


def measure_total_rows(table: Table) -> dict[str, Row]:
    """For the selected core table, return {measure: primary 'Total' Row}
    (loans & advances total, excluding the 'including debt securities' line)."""
    out: dict[str, Row] = {}
    measure = None
    for r in table.rows:
        lab = normalise(r.label)
        if "coverage" in lab and not any(ch.isdigit() for ch in lab):
            measure = None
            continue
        m = _measure_of(r.label)
        if m:
            measure = m
            continue
        if measure is None:
            continue
        if label_is(r.label, ["total"]) and "including" not in lab and measure not in out:
            out[measure] = r
    return out


TRIPLET_LABELS = [
    "total loans and advances to customers",
    "loans and advances to customers",
    "total loans and advances at amortised cost",
    "total financial assets at amortised cost",
    "loans and advances at amortised cost",
    "customer loans", "loans to customers",
]


def _headline_triplet(doc, pages: list[int]):
    """Firm-agnostic fallback: find a 'loans and advances to customers' row whose
    first three numeric cells are gross / ECL / net (net = gross - |ECL|). Returns
    (pdf_index, gross, ecl, net, unit, source_label) or None."""
    def priority(label: str) -> int:
        lab = normalise(label)
        for k, syn in enumerate(TRIPLET_LABELS):
            if normalise(syn) in lab:
                return k
        return len(TRIPLET_LABELS)

    best = None        # (priority, -gross) is minimised; lower priority index wins
    best_key = None
    for pidx, t in tables_for_pages(doc, pages):
        for r in t.rows:
            if not label_is(r.label, TRIPLET_LABELS):
                continue
            nums = [v for v in r.nums() if v is not None]
            if len(nums) < 3:
                continue
            g, e, n = nums[0], nums[1], nums[2]
            if not g or g <= 0 or abs(e) >= 0.5 * abs(g):
                continue
            if abs((g - abs(e)) - n) <= max(0.05, 0.02 * abs(g)):
                key = (priority(r.label), -g)
                if best_key is None or key < best_key:
                    best_key = key
                    best = (pidx, g, abs(e), n, t.unit, r.label.strip()[:70])
    return best


def extract_core(doc, pages: list[int], preselected=None) -> Section:
    sec = Section(key="core", title="1) Core ECL / Coverage Table")
    best = preselected or select_core_table(doc, pages)
    if best is None:
        # Fallback: generic headline gross/ECL/net triplet (Santander, NatWest, ...)
        trip = _headline_triplet(doc, pages)
        if trip is not None:
            pidx, g, e, n, unit, lbl = trip
            cov = round(100.0 * e / g, 2) if g else None
            src = lbl or "Loans and advances to customers"
            block = TableBlock(title="Core ECL / coverage (headline)",
                               columns=["Item", f"Value ({unit})" if unit else "Value"],
                               citation=cite(doc, pidx, src))
            block.rows = [
                [Cell("Gross exposure", "Gross exposure"),
                 Cell("gross", g, unit, Status.EXACT, Confidence.HIGH, cite(doc, pidx, src))],
                [Cell("Impairment allowance (ECL)", "Impairment allowance (ECL)"),
                 Cell("ecl", e, unit, Status.EXACT, Confidence.HIGH, cite(doc, pidx, src))],
                [Cell("Net exposure", "Net exposure"),
                 Cell("net", n, unit, Status.EXACT, Confidence.HIGH, cite(doc, pidx, src))],
                [Cell("Coverage ratio (%)", "Coverage ratio (%)"),
                 Cell("cov", cov, "%", Status.DERIVED, Confidence.HIGH, cite(doc, pidx, src),
                      "Derived as ECL / gross.")],
            ]
            block.note = ((f"All figures in {unit}. " if unit else "") +
                          "Headline gross/ECL/net read from the 'loans and advances to "
                          "customers' line; product/stage breakdown not parsed for this "
                          "firm's layout. Net = gross − ECL validated.")
            sec.tables.append(block)
            sec.missing.append("product breakdown (not parsed for this firm's table layout)")
            sec.notes.append("Net receivables before ECL not separately disclosed; "
                             "gross is the pre-ECL exposure.")
            return sec
        sec.missing = ["gross receivables", "ECL allowance", "net receivables",
                       "coverage ratio"]
        sec.notes.append("No loans-and-advances / amortised-cost coverage table "
                         "could be located; core figures NOT DISCLOSED in scanned pages.")
        return sec

    pidx, table = best
    unit = table.unit
    src = "Loans and advances at amortised cost"

    # Walk rows tracking measure; capture totals + product breakdown.
    # setdefault (first occurrence wins) + measure-reset on a "Coverage" header
    # stop a trailing coverage section from overwriting net values.
    totals: dict[str, dict[str, float]] = {"gross": {}, "ecl": {}, "net": {}}
    products: dict[str, dict[str, float]] = {}   # product -> {gross,ecl,net}
    proxy_label_used: Optional[str] = None
    gross_header_is_proxy = False
    measure: Optional[str] = None
    for r in table.rows:
        lab = normalise(r.label)
        if "coverage" in lab and not any(ch.isdigit() for ch in lab):
            measure = None              # coverage block: stop capturing
            continue
        m = _measure_of(r.label)
        if m:
            measure = m
            if m == "gross" and not any(h in lab for h in
                                        ("gross exposure", "gross carrying amount",
                                         "gross receivables", "gross loans")):
                # gross header is a substitute label (e.g. "loans and advances")
                for proxy in GROSS_PROXY_LABELS:
                    if proxy in lab:
                        gross_header_is_proxy = True
                        proxy_label_used = proxy
            continue
        if measure is None:
            continue
        val = _row_total_value(table, r)
        if val is None:
            continue
        is_total = label_is(r.label, ["total"]) and "including" not in lab
        is_incl = "including" in lab
        if is_incl:
            totals[measure].setdefault("incl", val)
        elif is_total:
            totals[measure].setdefault("la", val)
        elif _is_product_row(r.label):
            products.setdefault(r.label, {}).setdefault(measure, val)

    # ---- headline coverage table (loans & advances, and incl. debt securities)
    def _consistent(g, e, n) -> bool:
        if g is None or e is None or n is None:
            return False
        return abs(g - e - n) <= max(1.0, 0.005 * abs(g))

    def make_leg(scope: str) -> dict[str, Cell]:
        g = totals["gross"].get(scope)
        e = totals["ecl"].get(scope)
        n = totals["net"].get(scope)
        cells: dict[str, Cell] = {}
        derived = {"gross": False, "ecl": False, "net": False}
        # Derive a missing leg, or correct a leg that is inconsistent with the
        # gross = ECL + net identity. Gross is the most reliable (largest,
        # rightmost) figure, so we trust gross and whichever of ECL/net agrees.
        if g is not None and e is not None and (n is None or not _consistent(g, e, n)):
            n = round(g - e, 3); derived["net"] = True
        elif g is not None and n is not None and (e is None or not _consistent(g, e, n)):
            e = round(g - n, 3); derived["ecl"] = True
        elif g is None and n is not None and e is not None:
            g = round(n + e, 3); derived["gross"] = True
        proxy_note = ""
        gstatus = Status.PROXY if gross_header_is_proxy else Status.EXACT
        if gross_header_is_proxy and proxy_label_used in GROSS_PROXY_LABELS:
            proxy_note = GROSS_PROXY_LABELS[proxy_label_used]
        cells["gross"] = Cell("Gross exposure", g, unit,
                              Status.DERIVED if derived["gross"] else gstatus,
                              Confidence.HIGH if g is not None else Confidence.LOW,
                              cite(doc, pidx, src, f"{scope} total"), proxy_note)
        cells["ecl"] = Cell("Impairment allowance (ECL)", e, unit,
                            Status.DERIVED if derived["ecl"] else Status.EXACT,
                            Confidence.HIGH if e is not None else Confidence.LOW,
                            cite(doc, pidx, src, f"{scope} total"),
                            "Derived as gross − net." if derived["ecl"] else "")
        cells["net"] = Cell("Net exposure", n, unit,
                            Status.DERIVED if derived["net"] else Status.EXACT,
                            Confidence.HIGH if n is not None else Confidence.LOW,
                            cite(doc, pidx, src, f"{scope} total"),
                            "Derived as gross − ECL." if derived["net"] else "")
        cov = round(100.0 * e / g, 2) if (e is not None and g) else None
        cells["cov"] = Cell("Coverage ratio (%)", cov, "%", Status.DERIVED,
                            Confidence.HIGH if cov is not None else Confidence.LOW,
                            cite(doc, pidx, src, f"{scope} total"),
                            "Derived as ECL / gross.")
        return cells

    la = make_leg("la")
    incl = make_leg("incl")
    have_incl = any(incl[k].value is not None for k in ("gross", "ecl", "net"))

    cols = ["Item", "Loans & advances"] + (["Incl. debt securities"] if have_incl else [])
    block = TableBlock(title="Core ECL / coverage", columns=cols,
                       citation=cite(doc, pidx, src))
    for key, name in [("gross", "Gross exposure"), ("ecl", "Impairment allowance (ECL)"),
                      ("net", "Net exposure"), ("cov", "Coverage ratio (%)")]:
        row_cells = [Cell(name, name), la[key]]
        if have_incl:
            row_cells.append(incl[key])
        block.rows.append(row_cells)
    block.note = (f"All figures in {unit}. " if unit else "") + \
        "Coverage and any missing gross/ECL/net leg are derived (net = gross − ECL)."
    sec.tables.append(block)

    # ---- product breakdown (only rows with both gross and ECL)
    prod_rows = []
    for name, d in products.items():
        g = d.get("gross"); e = d.get("ecl"); n = d.get("net")
        if g is None and e is None:
            continue
        if n is None and g is not None and e is not None:
            n = round(g - e, 3)
        cov = round(100.0 * e / g, 2) if (e is not None and g) else None
        prod_rows.append((name, g, e, n, cov))
    if prod_rows:
        pblock = TableBlock(
            title="Product breakdown (Gross / ECL / Net / Coverage)",
            columns=["Product", f"Gross ({unit})", f"ECL ({unit})",
                     f"Net ({unit})", "Coverage %"],
            citation=cite(doc, pidx, src))
        for name, g, e, n, cov in prod_rows:
            pblock.rows.append([
                Cell(name, name),
                Cell("gross", g, unit, Status.EXACT, Confidence.HIGH),
                Cell("ecl", e, unit, Status.EXACT, Confidence.HIGH),
                Cell("net", n, unit,
                     Status.DERIVED if d.get("net") is None else Status.EXACT,
                     Confidence.HIGH),
                Cell("cov", cov, "%", Status.DERIVED, Confidence.HIGH),
            ])
        sec.tables.append(pblock)

    # ---- net-before-ECL explicit treatment
    nbe_found = any(label_is(r.label, NET_BEFORE_ECL_SYNONYMS) for r in table.rows)
    if not nbe_found:
        sec.missing.append("net receivables before ECL (not separately disclosed)")
        sec.notes.append(
            "'Net receivables before ECL' is not disclosed as a separate line; the "
            "gross figure is the pre-ECL exposure and net = gross − ECL.")
    return sec
