"""Comprehensive IFRS 9 profile of Barclays annual report."""
import sys
import re
import pdfplumber

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

PDF = r"c:\Users\muskan.saha\Downloads\IFRS9_benchmarking\Barclays-Bank-UK-PLC-Annual-Report-2025.pdf"

def extract_folio(text):
    """Extract printed folio number: short integer alone on a line."""
    folios = re.findall(r"(?m)^\s*(\d{1,4})\s*$", text)
    return folios

def scan_phrase(pdf, phrase, case_sens=False):
    """Scan all pages for a phrase."""
    hits = []
    needle = phrase if case_sens else phrase.lower()
    for i in range(len(pdf.pages)):
        txt = (pdf.pages[i].extract_text() or "")
        txt_search = txt if case_sens else txt.lower()
        if needle in txt_search:
            hits.append(i)
    return hits

with pdfplumber.open(PDF) as pdf:
    n = len(pdf.pages)
    print("="*80)
    print("GOAL 1: PAGE COUNT & TEXT EXTRACTABILITY")
    print("="*80)
    print(f"Total pages: {n}")
    
    sample_indices = [0, 1, n//10, n//4, n//2, 3*n//4, n-3, n-2, n-1]
    sample_indices = [i for i in sample_indices if 0 <= i < n]
    sample_indices = sorted(set(sample_indices))
    
    print("\nText length on sampled pages (0-based PDF indices):")
    print(f"{'PDF Index':<12} {'Char Count':<15} {'Status':<20}")
    print("-" * 47)
    
    folio_map = {}
    for i in sample_indices:
        txt = pdf.pages[i].extract_text() or ""
        status = "GOOD" if len(txt) > 500 else "WARN: scanned?" if len(txt) < 100 else "OK"
        print(f"{i:<12} {len(txt):<15} {status:<20}")
        folios = extract_folio(txt)
        if folios:
            folio_map[i] = folios[0]
    
    print(f"\nExtracted folios from sampled pages: {folio_map}")
    
    if folio_map:
        pairs = list(folio_map.items())
        offsets = [int(folio) - pdf_idx for pdf_idx, folio in pairs]
        print(f"Folio offsets (printed - pdf_idx): {offsets}")
        if len(set(offsets)) == 1:
            print(f"  --> CONSTANT offset: {offsets[0]}")
    
    print("\n" + "="*80)
    print("GOAL 2 & 3: LOCATE KEY SECTIONS (IFRS 9 / ECL)")
    print("="*80)
    
    phrases = [
        "loans and advances at amortised cost",
        "expected credit loss",
        "impairment allowance",
        "loss allowance",
        "stage 1",
        "significant increase in credit risk",
        "reconciliation",
        "30 days past due",
        "post model adjustment",
        "overlay",
    ]
    
    phrase_hits = {}
    for phrase in phrases:
        hits = scan_phrase(pdf, phrase, case_sens=False)
        phrase_hits[phrase] = hits
        if hits:
            print(f"\n{phrase}:")
            print(f"  PDF indices: {hits[:12]}")
    
    print(f"\n--- Staging tables (Stage 1+2+3 same page) ---")
    staging_pages = []
    for i in range(n):
        txt = (pdf.pages[i].extract_text() or "").lower()
        if "stage 1" in txt and "stage 2" in txt and "stage 3" in txt:
            staging_pages.append(i)
    if staging_pages:
        print(f"  PDF indices: {staging_pages}")
    
    print(f"\n--- Reconciliation + ECL/allowance ---")
    recon_pages = []
    for i in range(n):
        txt = (pdf.pages[i].extract_text() or "").lower()
        if "reconciliation" in txt and ("ecl" in txt or "allowance" in txt):
            recon_pages.append(i)
    if recon_pages:
        print(f"  PDF indices: {recon_pages}")
    
    print("\n" + "="*80)
    print("GOAL 4: TABLE EXTRACTION QUALITY")
    print("="*80)
    
    test_pages = []
    if phrase_hits.get("loans and advances at amortised cost"):
        test_pages.extend(phrase_hits["loans and advances at amortised cost"][:2])
    if staging_pages:
        test_pages.extend(staging_pages[:2])
    if recon_pages:
        test_pages.extend(recon_pages[:1])
    
    test_pages = sorted(set(test_pages))[:3]
    print(f"Testing on {len(test_pages)} pages: {test_pages}\n")
    
    for pdf_idx in test_pages:
        page = pdf.pages[pdf_idx]
        txt = (page.extract_text() or "")[:1500]
        
        print(f"\n--- PDF INDEX {pdf_idx} ---")
        safe_txt = txt.encode('utf-8', 'replace').decode('utf-8', 'replace')
        print("Text snippet (first 1500 chars):")
        print(safe_txt)
        
        tables = page.extract_tables()
        print(f"\nextract_tables() returned {len(tables)} tables")
        
        if tables:
            for t_idx, table in enumerate(tables[:2]):
                print(f"\nTable {t_idx}: {len(table)} rows x {len(table[0]) if table else 0} cols")
                for row in table[:8]:
                    safe_row = []
                    for cell in row:
                        if cell is None:
                            safe_row.append(None)
                        else:
                            s = str(cell).encode('utf-8', 'replace').decode('utf-8', 'replace')
                            safe_row.append(s[:60])
                    print(f"  {safe_row}")
                if len(table) > 8:
                    print(f"  ... ({len(table)-8} more rows)")
    
    print("\n" + "="*80)
    print("GOAL 5: UNIT DETECTION")
    print("="*80)
    
    units = ["pound", "million", "millions", "all amounts", "gbp", "currency"]
    
    unit_hits = {}
    for unit in units:
        for i in range(n):
            txt = (pdf.pages[i].extract_text() or "").lower()
            if unit.lower() in txt:
                if unit not in unit_hits:
                    unit_hits[unit] = []
                unit_hits[unit].append(i)
    
    print("\nUnit phrase mentions:")
    for unit, pages in sorted(unit_hits.items(), key=lambda x: -len(x[1])):
        print(f"  {unit:<20} appears on {len(pages):3d} pages, first: {pages[0]}")
    
    print("\nSearching for unit statement in early pages:")
    for i in range(min(n, 15)):
        txt = pdf.pages[i].extract_text() or ""
        match = re.search(r"(all amounts[^.\n]{0,100})", txt, re.IGNORECASE)
        if match:
            safe_match = match.group(1).encode('utf-8', 'replace').decode('utf-8', 'replace')
            print(f"  PDF {i}: {safe_match}")

print("\n" + "="*80)
print("PROFILE COMPLETE")
print("="*80)
