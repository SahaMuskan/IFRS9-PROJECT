"""Deep dive into ECL staging and movement tables."""
import sys
import re
import pdfplumber
import json

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

PDF = r"c:\Users\muskan.saha\Downloads\IFRS9_benchmarking\Barclays-Bank-UK-PLC-Annual-Report-2025.pdf"

def safe_str(s, maxlen=100):
    if s is None:
        return None
    s = str(s).encode('utf-8', 'replace').decode('utf-8', 'replace')
    if len(s) > maxlen:
        return s[:maxlen] + "..."
    return s

with pdfplumber.open(PDF) as pdf:
    n = len(pdf.pages)
    
    # Focus on the core ECL/staging section: pages 98-120 (expected to have tables)
    print("="*80)
    print("DETAILED TABLE EXTRACTION: Pages 98-120 (Core ECL section)")
    print("="*80)
    
    for pdf_idx in range(98, 121):
        if pdf_idx >= n:
            break
        
        page = pdf.pages[pdf_idx]
        txt = page.extract_text() or ""
        
        # Check for key ECL markers
        has_stage = "stage 1" in txt.lower() and "stage 2" in txt.lower()
        has_recon = "reconciliation" in txt.lower()
        has_loans = "loans" in txt.lower()
        
        marker = ""
        if has_stage:
            marker += "[STAGING] "
        if has_recon:
            marker += "[RECON] "
        if has_loans:
            marker += "[LOANS] "
        
        # Extract folio (printed page number)
        folios = re.findall(r"(?m)^\s*(\d{3,4})\s*$", txt)
        folio_str = f"(folio: {folios[0]})" if folios else "(folio: ?)"
        
        print(f"\nPDF {pdf_idx:3d} {marker}{folio_str}")
        print(f"  Text length: {len(txt)} chars")
        
        tables = page.extract_tables()
        print(f"  Tables: {len(tables)}")
        
        if tables:
            for t_idx, table in enumerate(tables):
                if table:
                    rows, cols = len(table), len(table[0])
                    print(f"    Table {t_idx}: {rows} rows x {cols} cols")
                    # Show first 3 rows
                    for row in table[:3]:
                        cells = [safe_str(c, 50) for c in row]
                        print(f"      {cells}")
                    if rows > 3:
                        print(f"      ... ({rows-3} more rows)")

    print("\n" + "="*80)
    print("FOLIO MAPPING DEEP DIVE")
    print("="*80)
    
    # Sample several pages to find folio pattern
    folio_samples = {}
    for idx in [1, 5, 10, 50, 97, 98, 103, 119, 150, 200, 250, 280]:
        if idx >= n:
            continue
        txt = pdf.pages[idx].extract_text() or ""
        folios = re.findall(r"(?m)^\s*(\d{2,4})\s*$", txt)
        if folios:
            folio_samples[idx] = int(folios[0])
            print(f"PDF {idx:3d} -> folio {folios[0]}")
    
    if len(folio_samples) >= 2:
        items = sorted(folio_samples.items())
        offsets = [folio - idx for idx, folio in items]
        print(f"\nOffsets: {offsets}")
        if len(set(offsets)) == 1:
            print(f"CONSTANT OFFSET: {offsets[0]}")
        else:
            print(f"VARYING OFFSETS (non-linear)")

    print("\n" + "="*80)
    print("UNITS IN TABLE HEADERS (sampling 103-107)")
    print("="*80)
    
    for idx in range(103, 108):
        if idx >= n:
            break
        page = pdf.pages[idx]
        txt = (page.extract_text() or "")[:3000]
        
        # Look for unit markers
        units = re.findall(r"(£[^a-z]*(?:m|million|bn)?)", txt, re.IGNORECASE)
        if units:
            print(f"\nPDF {idx}: {units[:3]}")
        
        tables = page.extract_tables()
        if tables:
            for table in tables[:1]:
                print(f"  First table header row: {[safe_str(c, 40) for c in table[0][:5]]}")

