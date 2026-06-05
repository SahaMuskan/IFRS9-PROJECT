import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ifrs9.pdfdoc import PdfDocument
from ifrs9.locate import ranked_pages
from ifrs9.extract_core import select_core_table, measure_total_rows
from ifrs9.tables import map_stage_columns

pdf = sys.argv[1]
doc = PdfDocument(pdf)
core_pages = ranked_pages(doc, "core", top_n=20)
sel = select_core_table(doc, core_pages)
print("selected:", sel[0] if sel else None)
pidx, table = sel
print("n columns:", len(table.columns), "centers:", [round(c.center,1) for c in table.columns])
cols = map_stage_columns(doc.page_words(pidx), table)
print("stage cols:", cols)
rows = measure_total_rows(table)
print("measure rows:", {k: (v.label[:30], v.values) for k, v in rows.items()})
doc.close()
