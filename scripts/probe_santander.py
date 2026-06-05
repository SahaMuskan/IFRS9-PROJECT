import pdfplumber
import re
from collections import defaultdict

pdf_path = r"C:\Users\muskan.saha\Downloads\IFRS9_benchmarking\SantanderUKplc2025AnnualReport.pdf"

pdf = pdfplumber.open(pdf_path)
print(f"[INFO] PDF: {len(pdf.pages)} pages\n")

print("=" * 80)
print("1. PAGE COUNT & TEXT EXTRACTABILITY")
print("=" * 80)

sample_indices = [0, 10, 25, 50, 100, 150, 200, 250, min(300, len(pdf.pages) - 1)]
sample_indices = [i for i in sample_indices if i < len(pdf.pages)]

text_stats = {}
for idx in sample_indices:
    page = pdf.pages[idx]
    text = page.extract_text()
    char_count = len(text) if text else 0
    text_stats[idx] = char_count
    status = "OK" if char_count > 200 else "LOW" if char_count > 50 else "SPARSE"
    print(f"  Page {idx:3d}: {char_count:6d} chars [{status}]")

avg_chars = sum(text_stats.values()) / len(text_stats) if text_stats else 0
print(f"  Average: {avg_chars:.0f} chars/page\n")

print("=" * 80)
print("2. FOLIO OFFSET")
print("=" * 80)

folio_pattern = re.compile(r'(\d{2,3})\s*$', re.MULTILINE)
folios_found = []

for idx in sample_indices[:6]:
    page = pdf.pages[idx]
    text = page.extract_text() or ""
    lines = text.split('\n')
    last_line = lines[-1] if lines else ""
    
    match = folio_pattern.search(last_line)
    if match:
        folio = int(match.group(1))
        if 1 <= folio <= 500:
            offset = folio - idx
            folios_found.append((idx, folio, offset))
            print(f"  PDF idx {idx:3d} -> folio {folio:3d} (offset={offset:+3d})")

if folios_found:
    offsets = [o[2] for o in folios_found]
    print(f"  Consistency: {set(offsets)}\n")

print("=" * 80)
print("3. KEY SECTIONS")
print("=" * 80)

keywords = {
    "loans_section": [r"loans and advances", r"customer loans"],
    "ecl_section": [r"expected credit loss", r"impairment loss"],
    "staging": [r"stage 1", r"stage 2", r"stage 3"],
    "movement": [r"reconciliation", r"movement"],
    "sicr": [r"significant increase in credit risk"],
    "scenario": [r"scenario", r"weighting"],
    "pma": [r"post model adjustment", r"overlay"],
    "climate": [r"climate"],
}

found_sections = defaultdict(set)

for page_idx, page in enumerate(pdf.pages):
    text = (page.extract_text() or "").lower()
    for section, patterns in keywords.items():
        for pattern in patterns:
            if re.search(pattern, text):
                found_sections[section].add(page_idx)
                break

for section in sorted(keywords.keys()):
    indices = sorted(found_sections[section])
    if indices:
        if len(indices) == 1:
            print(f"  {section:20s}: page {indices[0]}")
        else:
            print(f"  {section:20s}: pages {min(indices)}-{max(indices)} ({len(indices)} pages)")
    else:
        print(f"  {section:20s}: NOT FOUND")

print()

print("=" * 80)
print("4. TABLE EXTRACTION QUALITY")
print("=" * 80)

candidate_pages = []
for section in ["loans_section", "staging", "movement"]:
    if found_sections[section]:
        candidate_pages.append(min(found_sections[section]))

if not candidate_pages:
    candidate_pages = [100, 150, 200]

candidate_pages = sorted(set([p for p in candidate_pages if p < len(pdf.pages)]))[:3]

for page_idx in candidate_pages:
    page = pdf.pages[page_idx]
    text = page.extract_text() or ""
    tables = page.extract_tables()
    
    print(f"\n--- PDF Page {page_idx} ---")
    print(f"Text (first 250 chars): {text[:250].replace(chr(10), ' ')}")
    print(f"Tables found: {len(tables)}")
    
    if tables and len(tables) > 0:
        table = tables[0]
        print(f"Table 0: {len(table)} rows, {max(len(r) for r in table if r) if table else 0} cols")
        print("First 2 rows:")
        for r_idx, row in enumerate(table[:2]):
            print(f"  {row}")

print("\n")

print("=" * 80)
print("5. MONETARY UNITS")
print("=" * 80)

units = {}
for page_idx in range(min(60, len(pdf.pages))):
    text = pdf.pages[page_idx].extract_text() or ""
    matches = re.findall(r"£\s*m(?:illions?)?|£\s*'?000", text)
    for m in matches:
        units[m] = units.get(m, 0) + 1

if units:
    print("Units detected:")
    for unit, count in sorted(units.items(), key=lambda x: -x[1])[:5]:
        print(f"  '{unit}': {count}x")
else:
    print("  (None explicitly stated)")

print("\n" + "=" * 80)
print("DONE")
print("=" * 80)

pdf.close()
