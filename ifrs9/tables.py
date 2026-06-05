"""Word-bounding-box table reconstruction.

`pdfplumber.extract_tables()` collapses columns for some firms (Barclays,
Santander), so we reconstruct grids from word positions instead:

  1. cluster words into rows by their vertical position (`top`);
  2. find numeric columns by clustering the right edges (`x1`) of number tokens
     (financial figures are right-aligned, so their right edges line up);
  3. the label of a row is the text to the left of the first numeric column;
  4. column headers are recovered by assigning text words above the data rows to
     the nearest numeric column.

This is firm-agnostic: it depends only on geometry, not on ruled lines.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .config import normalise
from .units import is_number_token, parse_number, detect_unit_in_text


# ---------------------------------------------------------------------------
# Row clustering
# ---------------------------------------------------------------------------
@dataclass
class RawRow:
    top: float
    bottom: float
    words: list[dict]          # sorted left-to-right

    @property
    def text(self) -> str:
        return " ".join((w.get("text") or "") for w in self.words)


def cluster_rows(words: list[dict], y_tol: float = 3.0) -> list[RawRow]:
    """Group words into visual rows by vertical proximity."""
    ws = [w for w in words if (w.get("text") or "").strip()]
    ws.sort(key=lambda w: (round(w.get("top", 0.0), 1), w.get("x0", 0.0)))
    rows: list[RawRow] = []
    for w in ws:
        top = w.get("top", 0.0)
        bottom = w.get("bottom", top)
        placed = False
        for r in rows:
            # same row if vertical centres are close
            if abs(((r.top + r.bottom) / 2) - ((top + bottom) / 2)) <= y_tol:
                r.words.append(w)
                r.top = min(r.top, top)
                r.bottom = max(r.bottom, bottom)
                placed = True
                break
        if not placed:
            rows.append(RawRow(top=top, bottom=bottom, words=[w]))
    for r in rows:
        r.words.sort(key=lambda w: w.get("x0", 0.0))
    rows.sort(key=lambda r: r.top)
    return rows


def split_blocks(rows: list[RawRow], gap_factor: float = 2.2) -> list[list[RawRow]]:
    """Split a page's rows into blocks separated by unusually large vertical gaps."""
    if not rows:
        return []
    gaps = []
    for a, b in zip(rows, rows[1:]):
        gaps.append(b.top - a.bottom)
    if not gaps:
        return [rows]
    med = sorted(g for g in gaps if g >= 0)
    typ = med[len(med) // 2] if med else 0.0
    threshold = max(typ * gap_factor, typ + 6.0)
    blocks: list[list[RawRow]] = []
    cur: list[RawRow] = [rows[0]]
    for prev, r in zip(rows, rows[1:]):
        if (r.top - prev.bottom) > threshold:
            blocks.append(cur)
            cur = [r]
        else:
            cur.append(r)
    blocks.append(cur)
    return blocks


# ---------------------------------------------------------------------------
# Column detection
# ---------------------------------------------------------------------------
@dataclass
class Column:
    lo: float
    hi: float
    center: float
    header: str = ""


def _numeric_words(rows: list[RawRow]) -> list[dict]:
    out = []
    for r in rows:
        for w in r.words:
            if is_number_token(w.get("text", "")):
                out.append(w)
    return out


def detect_columns(rows: list[RawRow], gap: float = 9.0) -> list[Column]:
    """Cluster right edges (x1) of numeric words into columns."""
    nums = _numeric_words(rows)
    if not nums:
        return []
    edges = sorted((w["x1"] for w in nums))
    clusters: list[list[float]] = [[edges[0]]]
    for e in edges[1:]:
        if e - clusters[-1][-1] <= gap:
            clusters[-1].append(e)
        else:
            clusters.append([e])
    cols: list[Column] = []
    for cl in clusters:
        # range across the words whose x1 falls in this cluster
        lo = min(w["x0"] for w in nums if cl[0] - gap <= w["x1"] <= cl[-1] + gap)
        hi = max(cl)
        cols.append(Column(lo=lo, hi=hi, center=(lo + hi) / 2))
    cols.sort(key=lambda c: c.center)
    return cols


# ---------------------------------------------------------------------------
# Table object
# ---------------------------------------------------------------------------
@dataclass
class Row:
    label: str
    values: list[Optional[str]]      # one per column (raw string token or None)
    top: float

    def nums(self) -> list[Optional[float]]:
        return [parse_number(v) if v is not None else None for v in self.values]


@dataclass
class Table:
    columns: list[Column]
    rows: list[Row]
    pdf_index: int
    caption: str = ""
    unit: Optional[str] = None
    block_top: float = 0.0

    # -- lookup helpers -------------------------------------------------------
    def find_row(self, synonyms: list[str], contains: bool = True) -> Optional[Row]:
        """First data row whose label matches any synonym (normalised)."""
        for syn in synonyms:
            s = normalise(syn)
            for r in self.rows:
                lab = normalise(r.label)
                if not lab:
                    continue
                if (s in lab) if contains else (lab == s):
                    return r
        return None

    def find_rows(self, synonyms: list[str]) -> list[Row]:
        out = []
        syns = [normalise(s) for s in synonyms]
        for r in self.rows:
            lab = normalise(r.label)
            if any(s in lab for s in syns):
                out.append(r)
        return out

    def column_index(self, header_synonyms: list[str]) -> Optional[int]:
        syns = [normalise(s) for s in header_synonyms]
        for idx, c in enumerate(self.columns):
            h = normalise(c.header)
            if any(s in h for s in syns):
                return idx
        return None


def _assign_to_columns(row: RawRow, columns: list[Column]) -> tuple[str, list[Optional[str]]]:
    """Return (label_text, values_per_column) for a clustered row.

    In the data rows of financial tables every numeric token belongs to a
    column and every non-numeric token belongs to the row label, so we split on
    token type. This reliably recovers full multi-word labels ("Retail
    mortgages") that a position-only split truncates.
    """
    if not columns:
        return row.text, []
    label_words: list[tuple[float, str]] = []
    values: list[Optional[str]] = [None] * len(columns)
    for w in row.words:
        cx = (w["x0"] + w["x1"]) / 2
        txt = (w.get("text") or "").strip()
        if not txt:
            continue
        if not is_number_token(txt):
            label_words.append((w["x0"], txt))
            continue
        # numeric token -> nearest column by right-edge / centre
        best, bestd = None, 1e9
        for idx, c in enumerate(columns):
            d = abs(w["x1"] - c.hi)
            if c.lo - 6 <= cx <= c.hi + 6:
                d = 0.0
            if d < bestd:
                best, bestd = idx, d
        if best is None:
            continue
        if values[best] is None:
            values[best] = txt
        else:
            values[best] = values[best] + " " + txt
    label_words.sort(key=lambda t: t[0])
    label = " ".join(t for _, t in label_words).strip()
    return label, values


def _recover_headers(header_rows: list[RawRow], columns: list[Column]) -> None:
    """Assign text in header rows to the nearest column (mutates Column.header)."""
    for hr in header_rows:
        for w in hr.words:
            txt = (w.get("text") or "").strip()
            if not txt:
                continue
            cx = (w["x0"] + w["x1"]) / 2
            best, bestd = None, 1e9
            for idx, c in enumerate(columns):
                d = abs(cx - c.center)
                if d < bestd:
                    best, bestd = idx, d
            if best is not None and bestd <= 40:
                columns[best].header = (columns[best].header + " " + txt).strip()


def map_stage_columns(words: list[dict], table: "Table") -> dict[str, Optional[int]]:
    """Map a table's columns to IFRS 9 stages using header-word positions.

    Returns column indices for keys: stage1, stage3, poci, total. Stage 2 is
    intentionally not mapped directly (firms split it into sub-columns); callers
    derive Stage 2 = Total - Stage1 - (Stage3 + POCI).
    """
    if not table.rows or not table.columns:
        return {}
    # First *real* data row = first row with >=3 numeric cells. Stage-number
    # header lines ("1"/"2"/"3") otherwise masquerade as data rows and push the
    # header band too high.
    real = [r for r in table.rows
            if sum(1 for v in r.values if v is not None) >= 3]
    data_top = min(r.top for r in real) if real else min(r.top for r in table.rows)
    centers = {"stage1": [], "stage2": [], "stage3": [], "poci": [], "total": []}
    band_lo = data_top - 80          # bounded look-back excludes narrative text
    hdr = [w for w in words
           if band_lo <= w.get("bottom", w.get("top", 0)) <= data_top + 1]
    hdr.sort(key=lambda w: (round(w.get("top", 0), 0), w.get("x0", 0)))
    for i, w in enumerate(hdr):
        txt = (w.get("text") or "").strip().lower()
        cx = (w["x0"] + w["x1"]) / 2
        if txt == "poci":
            centers["poci"].append(cx)
        elif txt.startswith("total"):
            centers["total"].append(cx)
        elif txt == "stage":
            # find the digit immediately to the right on the same line
            for w2 in hdr:
                if abs(w2.get("top", 0) - w.get("top", 0)) <= 4 and \
                        0 <= (w2["x0"] - w["x1"]) <= 14 and \
                        (w2.get("text") or "").strip() in ("1", "2", "3"):
                    d = (w2.get("text") or "").strip()
                    centers[f"stage{d}"].append((w["x0"] + w2["x1"]) / 2)
                    break

    def nearest_col(cx: float) -> Optional[int]:
        best, bestd = None, 1e9
        for idx, c in enumerate(table.columns):
            d = abs(c.center - cx)
            if d < bestd:
                best, bestd = idx, d
        return best

    out: dict[str, Optional[int]] = {}
    # total = rightmost grand-total header, else last column
    if centers["total"]:
        out["total"] = nearest_col(max(centers["total"]))
    else:
        out["total"] = len(table.columns) - 1
    out["stage1"] = nearest_col(min(centers["stage1"])) if centers["stage1"] else None
    out["poci"] = nearest_col(max(centers["poci"])) if centers["poci"] else None
    # stage3 = leftmost 'Stage 3' header to the left of POCI/total
    if centers["stage3"]:
        out["stage3"] = nearest_col(min(centers["stage3"]))
    else:
        out["stage3"] = None
    return out


def build_tables(words: list[dict], pdf_index: int, page_text: str = "") -> list[Table]:
    """Reconstruct all candidate tables on a page from its words."""
    rows = cluster_rows(words)
    blocks = split_blocks(rows)
    tables: list[Table] = []
    for block in blocks:
        cols = detect_columns(block)
        if len(cols) < 1:
            continue
        # separate header rows (no numeric words) at the top of the block
        data_rows: list[Row] = []
        header_rows: list[RawRow] = []
        seen_data = False
        for rr in block:
            has_num = any(is_number_token(w.get("text", "")) for w in rr.words)
            if not has_num and not seen_data:
                header_rows.append(rr)
                continue
            seen_data = True
            label, values = _assign_to_columns(rr, cols)
            data_rows.append(Row(label=label, values=values, top=rr.top))
        if not data_rows:
            continue
        _recover_headers(header_rows, cols)
        unit = detect_unit_in_text(" ".join(h.text for h in header_rows)) or \
            detect_unit_in_text(page_text)
        caption = header_rows[0].text if header_rows else ""
        tables.append(Table(columns=cols, rows=data_rows, pdf_index=pdf_index,
                            caption=caption, unit=unit,
                            block_top=block[0].top if block else 0.0))
    return tables
