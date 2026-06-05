"""Investigate a firm's core/staging candidate pages and dump reconstructed
tables so we can generalize the extractors. Usage: probe_firm.py <pdf> [section] [topn]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ifrs9.pdfdoc import PdfDocument
from ifrs9.locate import ranked_pages
from ifrs9.tables import build_tables

pdf = sys.argv[1]
section = sys.argv[2] if len(sys.argv) > 2 else "core"
topn = int(sys.argv[3]) if len(sys.argv) > 3 else 4
doc = PdfDocument(pdf)
pages = ranked_pages(doc, section, top_n=12)
print(f"FOLIO offset {doc.folio.offset}; [{section}] ranked pages (idx/printed):",
      [(p, doc.printed(p)) for p in pages[:12]])
for i in pages[:topn]:
    print(f"\n===== pdf idx {i} printed {doc.printed(i)} =====")
    for ti, t in enumerate(build_tables(doc.page_words(i), i, doc.page_text(i))):
        nrows = len(t.rows)
        if nrows < 2 or len(t.columns) < 2:
            continue
        print(f"  table{ti} unit={t.unit} cols={len(t.columns)} cap={t.caption[:50]!r}")
        for r in t.rows[:22]:
            vals = " | ".join((v if v is not None else "·") for v in r.values)
            print(f"     {r.label[:40]:40s} {vals}")
doc.close()
