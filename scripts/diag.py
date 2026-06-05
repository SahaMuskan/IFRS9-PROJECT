"""Diagnostic: folio offset, section page ranking, and reconstructed tables.

Usage: diag.py <pdf> [page_index ...]
If page indices are given, dumps reconstructed tables for those pages.
Otherwise prints folio offset + top ranked pages per section.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ifrs9.pdfdoc import PdfDocument
from ifrs9.locate import all_ranked
from ifrs9.tables import build_tables


def dump_page(doc, i):
    print(f"\n{'='*78}\nPDF index {i}  (printed folio: {doc.printed(i)}, "
          f"detected={doc.printed_detected(i)})")
    tables = build_tables(doc.page_words(i), i, doc.page_text(i))
    print(f"  -> {len(tables)} candidate table(s)")
    for ti, t in enumerate(tables):
        print(f"\n  -- table {ti}: unit={t.unit!r} caption={t.caption[:70]!r}")
        print(f"     columns ({len(t.columns)}): "
              + " | ".join(f"[{c.header[:18]}]" for c in t.columns))
        for r in t.rows[:30]:
            vals = " | ".join((v if v is not None else "·") for v in r.values)
            print(f"       {r.label[:42]:42s}  {vals}")


def main():
    pdf = sys.argv[1]
    doc = PdfDocument(pdf)
    print(f"PAGES: {doc.num_pages}  FOLIO OFFSET: {doc.folio.offset}")
    if len(sys.argv) > 2:
        for a in sys.argv[2:]:
            dump_page(doc, int(a))
    else:
        ranked = all_ranked(doc, top_n=12)
        for section, pages in ranked.items():
            shown = [(p, doc.printed(p)) for p in pages]
            print(f"\n[{section}] top pages (pdf_idx, printed):")
            for p, pr in shown:
                print(f"    idx={p:3d} printed={pr}")
    doc.close()


if __name__ == "__main__":
    main()
