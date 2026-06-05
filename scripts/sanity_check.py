"""Quick sanity check: is the Barclays PDF text-extractable, how many pages,
and how do printed folios map to PDF page indices?"""
import sys
import re
import pdfplumber

PDF = r"c:\Users\muskan.saha\Downloads\IFRS9_benchmarking\Barclays-Bank-UK-PLC-Annual-Report-2025.pdf"

with pdfplumber.open(PDF) as pdf:
    n = len(pdf.pages)
    print(f"PAGE COUNT: {n}")

    # Sample text length across the doc to detect scanned/image pages
    sample_idx = [0, 1, n // 4, n // 2, 100, 102, 103, 118, 122, 215]
    print("\n=== TEXT LENGTH PER SAMPLED PDF PAGE (idx is 0-based) ===")
    for i in sample_idx:
        if i >= n:
            continue
        txt = pdf.pages[i].extract_text() or ""
        # detect a printed folio: a short numeric token alone on a line
        folios = re.findall(r"(?m)^\s*(\d{1,4})\s*$", txt)
        print(f"  pdf_idx={i:4d}  chars={len(txt):6d}  candidate_folios={folios[:5]}")

    # Find which PDF pages mention key ECL phrases
    print("\n=== SEARCH for 'loans and advances at amortised cost' ===")
    needle = "loans and advances at amortised cost"
    hits = []
    for i in range(n):
        t = (pdf.pages[i].extract_text() or "").lower()
        if needle in t:
            hits.append(i)
    print(f"  matched pdf pages (0-based): {hits[:40]}")

    # Show a snippet from one likely table page to eyeball structure
    if hits:
        probe = hits[len(hits)//2]
        print(f"\n=== SNIPPET from pdf_idx={probe} (first 1500 chars) ===")
        print((pdf.pages[probe].extract_text() or "")[:1500])
