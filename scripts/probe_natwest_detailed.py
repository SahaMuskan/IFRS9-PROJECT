import pdfplumber
import re
from collections import defaultdict

pdf_path = r"C:\Users\muskan.saha\Downloads\IFRS9_benchmarking\natwest-annual-report.pdf"

print("=" * 100)
print("NATWEST DETAILED ANALYSIS - TABLE CONTENT & FOLIO OFFSET")
print("=" * 100)

with pdfplumber.open(pdf_path) as pdf:
    total_pages = len(pdf.pages)
    
    # --- FULL FOLIO OFFSET ANALYSIS ---
    print("\n[A] COMPLETE FOLIO OFFSET ANALYSIS:")
    folio_data = []
    folio_pattern = r"\b(\d{1,3})\s*$"
    
    for page_idx in range(total_pages):
        page = pdf.pages[page_idx]
        text = page.extract_text()
        if not text:
            continue
        
        lines = text.split('\n')
        for line in lines[-15:]:  # Last 15 lines
            match = re.search(folio_pattern, line.strip())
            if match:
                printed = int(match.group(1))
                offset = printed - page_idx
                folio_data.append((page_idx, printed, offset))
                if page_idx < 30 or page_idx % 50 == 0 or page_idx > total_pages - 10:
                    print(f"  PDF {page_idx:3d} -> Printed {printed:3d} (offset: {offset:+4d})")
                break
    
    # Analyze offset pattern
    if folio_data:
        offsets = [x[2] for x in folio_data]
        offset_ranges = {}
        for offset in set(offsets):
            count = offsets.count(offset)
            offset_ranges[offset] = count
        print(f"\n  Offset distribution: {sorted(offset_ranges.items())}")
    
    # --- DETAILED TABLE EXTRACTION FROM KEY PAGES ---
    print("\n[B] DETAILED TABLE EXTRACTION (Key Pages):\n")
    
    key_pages = {
        42: "ECL Movement / Scenario Weights",
        49: "Stage 1/2/3 Flow Statement",
        38: "Potential Staging Table",
        41: "SICR / Past Due Info",
    }
    
    for page_idx, description in sorted(key_pages.items()):
        if page_idx >= total_pages:
            continue
        
        page = pdf.pages[page_idx]
        text = page.extract_text()
        
        print(f"\n--- PAGE {page_idx}: {description} ---")
        print(f"Text length: {len(text) if text else 0} chars")
        
        if text:
            # Look for headers/structure
            lines = text.split('\n')[:30]
            print(f"Text preview (first 30 lines):")
            for i, line in enumerate(lines):
                print(f"  {i:2d}: {line[:90]}")
        
        tables = page.extract_tables()
        print(f"\nTables extracted: {len(tables) if tables else 0}")
        
        if tables:
            for t_idx, table in enumerate(tables):
                print(f"\n  TABLE {t_idx} (Rows: {len(table)}, Cols: {len(table[0]) if table else 0}):")
                
                # Print full table with cell alignment
                for r_idx, row in enumerate(table):
                    row_str = " | ".join(str(cell)[:35].ljust(35) if cell else " " * 35 for cell in row)
                    print(f"    {r_idx:2d}: {row_str}")
    
    # --- UNIT CONTEXT DETECTION ---
    print("\n\n[C] UNIT CONTEXT DETECTION:")
    
    # Pages with ECL content
    ecl_pages = [38, 39, 40, 41, 42]
    for page_idx in ecl_pages:
        if page_idx >= total_pages:
            continue
        
        page = pdf.pages[page_idx]
        text = page.extract_text()
        
        # Look for unit declarations
        unit_context = re.search(r"(in|stated in|expressed in|all figures in|figures are in).*?(£m|£ million|thousands|GBP)", text, re.IGNORECASE)
        
        if unit_context:
            print(f"  Page {page_idx}: '{unit_context.group(0)}'")
    
    # --- SPECIFIC KEYWORD CONTEXT ---
    print("\n[D] KEY PHRASE CONTEXT:")
    
    key_phrases = [
        ("SICR", r"(?i)significant\s+increase.*?risk"),
        ("Stage definitions", r"(?i)stage\s+[123].*?(?:defined|assessed)"),
        ("PMA", r"(?i)post.{0,3}model.*adjustment|PMA|overlay"),
    ]
    
    for phrase_name, pattern in key_phrases:
        for page_idx in range(min(100, total_pages)):
            page = pdf.pages[page_idx]
            text = page.extract_text()
            if not text:
                continue
            
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                # Get surrounding context (300 chars)
                start = max(0, match.start() - 150)
                end = min(len(text), match.end() + 150)
                context = text[start:end].replace('\n', ' ')
                print(f"\n  {phrase_name} (page {page_idx}):")
                print(f"    ...{context}...")
                break

print("\n" + "=" * 100)
