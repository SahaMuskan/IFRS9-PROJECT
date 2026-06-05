"""Run the pipeline on a single PDF -> JSON + standalone HTML (verification).

Usage: run_one.py <pdf-path-or-filename> [firm name]
If only a filename is given, it is resolved against the project root.
"""
import sys, os, json, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ifrs9.pipeline import run_pipeline
from ifrs9.render_html import render_report_html


def main():
    if len(sys.argv) < 2:
        print("usage: run_one.py <pdf> [firm name]")
        sys.exit(1)
    arg = sys.argv[1]
    path = arg if os.path.isabs(arg) else os.path.join(ROOT, arg)
    if not os.path.exists(path):
        print("file not found:", path)
        sys.exit(1)
    firm = sys.argv[2] if len(sys.argv) > 2 else None

    t0 = time.time()
    report = run_pipeline(path, firm_name=firm)
    dt = time.time() - t0

    outdir = os.path.join(ROOT, "data", "outputs")
    os.makedirs(outdir, exist_ok=True)
    slug = os.path.splitext(os.path.basename(path))[0]
    json_path = os.path.join(outdir, slug + ".json")
    html_path = os.path.join(outdir, slug + ".html")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report.to_dict(), f, indent=2, ensure_ascii=False, default=str)
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(render_report_html(report))

    print(f"Firm: {report.firm_name}  ({report.page_count} pages)  in {dt:.1f}s")
    print("JSON:", json_path)
    print("HTML:", html_path)
    for key in ("core", "staging", "movement", "model"):
        sec = report.sections.get(key)
        if sec:
            ntab = len(sec.tables); nitem = len(sec.items); nmiss = len(sec.missing)
            print(f"  {key:9s}: {ntab} table(s), {nitem} item(s), {nmiss} missing")


if __name__ == "__main__":
    main()
