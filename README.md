# IFRS 9 / ECL Peer Benchmarking

Offline, **rules-based** pipeline that reads peer banks' annual-report PDFs and produces a
structured, fully-cited IFRS 9 / expected-credit-loss benchmarking pack — per firm and as one
consolidated PDF. No LLM/API is used; nothing leaves the machine. Every figure is cited
(printed page + table/section) and shown in its correct unit (£m / £bn / $m). Anything not found
is reported as **NOT DISCLOSED** — never fabricated.

## Sections produced per firm
1. **Core ECL / coverage** — gross, ECL allowance, net, derived coverage (+ product breakdown where disclosed)
2. **Staging** — Stage 1/2/3/Total: gross, ECL, net, coverage
3. **Impairment movement** — opening → charge/release → write-offs → closing (mapped to a comparable bridge)
4. **Model design** — scenarios & weights, SICR, 30/90-DPD backstops, PMAs/overlays, climate treatment
5. **Notes** — disclosure status (EXACT / PROXY / DERIVED / NOT DISCLOSED) + confidence + caveats

## Setup (Windows, Python 3.14)
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run the website
Double-click **`run_website.bat`** (or run `.venv\Scripts\python.exe webapp\app.py`), then open
<http://127.0.0.1:5000>. Upload up to 12 PDFs → click a firm → click a section → download the
consolidated PDF.

> Use the venv's Python explicitly; a bare `python` may resolve to the Windows Store stub.

## Run from the command line
```powershell
# one report -> data/outputs/<name>.{json,html}
.venv\Scripts\python.exe scripts\run_one.py "MyBank-Annual-Report.pdf" "My Bank plc"

# several reports -> per-firm JSON/HTML + one consolidated PDF
.venv\Scripts\python.exe scripts\run_batch.py a.pdf b.pdf c.pdf
```

## Layout
- `ifrs9/` — extraction engine (PDF reading, word-bbox table reconstruction, the five section extractors, renderers)
- `webapp/` — Flask UI (upload → firm → section → consolidated PDF)
- `scripts/` — CLI runners + diagnostics

## Status / caveats
Tables vary a lot across firms. Sections 1–2 are strongest for retail-bank layouts; movement/model are
best-effort and clearly flagged. Compare coverage ratios with care: portfolio mix, entity scope
(group vs ring-fenced) and reporting unit (£m vs £bn) differ across firms.
