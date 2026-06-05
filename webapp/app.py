"""Flask web app for the IFRS 9 benchmarking pipeline.

Flow: user uploads up to 12 annual-report PDFs -> each is processed in a
background thread (the pipeline is ~1 min/report) -> the report page shows a
button per firm; clicking a firm reveals section buttons (1-5); clicking a
section fetches and renders that section (with citations). A consolidated PDF
of all firms can be downloaded.
"""
from __future__ import annotations

import os
import sys
import threading
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from flask import (Flask, request, jsonify, send_file, render_template,
                   abort, redirect, url_for)

from ifrs9.pipeline import run_pipeline
from ifrs9.render_html import CSS, render_section, render_status_table
from ifrs9.render_pdf import render_consolidated_pdf

UPLOAD_DIR = os.path.join(ROOT, "data", "uploads")
OUT_DIR = os.path.join(ROOT, "data", "outputs")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUT_DIR, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 400 * 1024 * 1024  # 400 MB total

# job_id -> {status, total, done, firms:[{slug,name,error}], reports:{slug:FirmReport}, error}
JOBS: dict[str, dict] = {}

SECTION_TITLES = {"core": "1) Core ECL / Coverage", "staging": "2) Staging",
                  "movement": "3) Movement", "model": "4) Model design",
                  "notes": "5) Notes / Status"}


def _slug(name: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "firm"


def _process(job_id: str, files: list[tuple[str, str]]):
    job = JOBS[job_id]
    try:
        for path, fname in files:
            try:
                rep = run_pipeline(path)
                slug = _slug(rep.firm_name)
                base = slug
                k = 2
                while slug in job["reports"]:
                    slug = f"{base}-{k}"; k += 1
                job["reports"][slug] = rep
                job["firms"].append({"slug": slug, "name": rep.firm_name,
                                     "file": fname, "error": None})
            except Exception as e:  # noqa
                job["firms"].append({"slug": None, "name": fname,
                                     "file": fname, "error": str(e)})
            job["done"] += 1
        job["status"] = "done"
    except Exception as e:  # noqa
        job["status"] = "error"
        job["error"] = str(e)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    files = request.files.getlist("pdfs")
    files = [f for f in files if f and f.filename.lower().endswith(".pdf")][:12]
    if not files:
        return redirect(url_for("index"))
    job_id = uuid.uuid4().hex[:12]
    saved = []
    job_dir = os.path.join(UPLOAD_DIR, job_id)
    os.makedirs(job_dir, exist_ok=True)
    for f in files:
        dest = os.path.join(job_dir, os.path.basename(f.filename))
        f.save(dest)
        saved.append((dest, os.path.basename(f.filename)))
    JOBS[job_id] = {"status": "running", "total": len(saved), "done": 0,
                    "firms": [], "reports": {}, "error": None}
    threading.Thread(target=_process, args=(job_id, saved), daemon=True).start()
    return redirect(url_for("report", job=job_id))


@app.route("/report")
def report():
    job = request.args.get("job", "")
    if job not in JOBS:
        return redirect(url_for("index"))
    return render_template("report.html", job=job)


@app.route("/api/job/<job>")
def api_job(job):
    j = JOBS.get(job)
    if not j:
        abort(404)
    return jsonify({"status": j["status"], "total": j["total"], "done": j["done"],
                    "firms": [{"slug": f["slug"], "name": f["name"], "error": f["error"]}
                              for f in j["firms"]],
                    "sections": list(SECTION_TITLES.items()),
                    "error": j["error"]})


@app.route("/api/section/<job>/<slug>/<section>")
def api_section(job, slug, section):
    j = JOBS.get(job)
    if not j or slug not in j["reports"]:
        abort(404)
    rep = j["reports"][slug]
    if section == "notes":
        html = ("<h2>5) Notes — Disclosure Status & Confidence</h2>"
                + render_status_table(rep))
        ns = rep.sections.get("notes")
        if ns:
            for n in ns.notes:
                html += f"<div class='note legend'>{n}</div>"
    else:
        sec = rep.sections.get(section)
        html = render_section(sec) if sec else "<p>Section not available.</p>"
    return jsonify({"html": html, "css": CSS})


@app.route("/download/<job>")
def download(job):
    j = JOBS.get(job)
    if not j or not j["reports"]:
        abort(404)
    out = os.path.join(OUT_DIR, f"IFRS9_consolidated_{job}.pdf")
    render_consolidated_pdf(list(j["reports"].values()), out)
    return send_file(out, as_attachment=True,
                     download_name="IFRS9_consolidated_benchmarking.pdf")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
