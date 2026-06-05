"""Run the pipeline on several PDFs -> per-firm JSON/HTML + one consolidated PDF.

Usage: run_batch.py <pdf1> [pdf2 ...]   (filenames resolved against project root)
"""
import sys, os, json, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ifrs9.pipeline import run_pipeline
from ifrs9.render_html import render_report_html
from ifrs9.render_pdf import render_consolidated_pdf

outdir = os.path.join(ROOT, "data", "outputs")
os.makedirs(outdir, exist_ok=True)

paths = []
for a in sys.argv[1:]:
    paths.append(a if os.path.isabs(a) else os.path.join(ROOT, a))

reports = []
for p in paths:
    if not os.path.exists(p):
        print("skip (not found):", p); continue
    t0 = time.time()
    rep = run_pipeline(p)
    reports.append(rep)
    slug = os.path.splitext(os.path.basename(p))[0]
    json.dump(rep.to_dict(), open(os.path.join(outdir, slug + ".json"), "w",
              encoding="utf-8"), indent=2, ensure_ascii=False, default=str)
    open(os.path.join(outdir, slug + ".html"), "w", encoding="utf-8").write(
        render_report_html(rep))
    print(f"  {rep.firm_name}: {time.time()-t0:.1f}s")

if reports:
    pdf_path = os.path.join(outdir, "IFRS9_consolidated_benchmarking.pdf")
    render_consolidated_pdf(reports, pdf_path)
    print("Consolidated PDF:", pdf_path)
