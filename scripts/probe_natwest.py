import pdfplumber
import re
from collections import defaultdict

pdf_path = r"C:\Users\muskan.saha\Downloads\IFRS9_benchmarking\natwest-annual-report.pdf"

print("=" * 80)
print("NATWEST IFRS 9 ECL DISCLOSURE PROFILE")
print("=" * 80)

with pdfplumber.open(pdf_path) as pdf:
    total_pages = len(pdf.pages)
    print(f"\n[1] TOTAL PAGES: {total_pages}\n")
    
    # --- PAGE COUNT AND EXTRACTABILITY ---
    print("[2] TEXT EXTRACTABILITY (sample pages):")
    sample_indices = [0, 50, 100, 150, 200, 250, 300, 350]
    sample_indices = [i for i in sample_indices if i < total_pages]
    
    for idx in sample_indices:
        page = pdf.pages[idx]
        text = page.extract_text()
        chars_count = len(text) if text else 0
        print(f"  Page {idx:3d}: {chars_count:6d} chars", end="")
        if chars_count < 100:
            print(" <- NEAR ZERO (likely scanned image)")
        else:
            print()
    
    # --- KEYWORD SCAN ACROSS ALL PAGES ---
    print("\n[3] KEYWORD LOCATION SCAN (scanning all pages for candidate indices):")
    
    keywords = {
        "loans": r"(?i)loans\s+(to\s+)?customers|loans\s+and\s+advances",
        "ecl": r"(?i)expected\s+credit\s+loss|ECL|impairment\s+provisions?|loss\s+allowance",
        "staging": r"(?i)stage\s+[123]",
        "movement": r"(?i)reconciliation|movement.*(?:ecl|provision|allowance)|ecl.*movement",
        "sicr": r"(?i)significant\s+increase\s+in\s+credit\s+risk|SICR",
        "scenario": r"(?i)scenario.*weight|economic.*scenario",
        "past_due": r"(?i)30\s+days\s+past\s+due|backstop",
        "pma": r"(?i)post.{0,2}model\s+adjustment|PMA|overlay|economic\s+uncertainty",
        "climate": r"(?i)climate",
    }
    
    hits = defaultdict(list)
    
    for page_idx, page in enumerate(pdf.pages):
        text = page.extract_text()
        if not text:
            continue
        
        for kw_name, pattern in keywords.items():
            if re.search(pattern, text):
                hits[kw_name].append(page_idx)
    
    for kw, pages in sorted(hits.items()):
        # Get unique pages and first 5
        unique_pages = sorted(set(pages))[:5]
        print(f"  {kw:15s}: pages {unique_pages}")
    
    # --- EXTRACT PRINTED PAGE NUMBERS ---
    print("\n[4] PRINTED PAGE NUMBER DETECTION:")
    folio_pattern = r"(\d+)\s*$"  # page number at end of line
    
    offset_candidates = []
    for idx in sample_indices[:5]:  # Check first 5 samples
        page = pdf.pages[idx]
        text = page.extract_text()
        if not text:
            continue
        
        lines = text.split('\n')
        for line in lines[-10:]:  # Last 10 lines likely to have folio
            match = re.search(folio_pattern, line.strip())
            if match:
                printed = int(match.group(1))
                offset = printed - idx
                offset_candidates.append(offset)
                print(f"  PDF page {idx}: found '{printed}' -> offset = {offset}")
                break
    
    if offset_candidates:
        if len(set(offset_candidates)) == 1:
            const_offset = offset_candidates[0]
            print(f"  => CONSTANT OFFSET: {const_offset}")
        else:
            print(f"  => VARYING OFFSET: {offset_candidates}")
    else:
        print("  => No printed page numbers detected in sample")
    
    # --- DETAILED SECTION LOCATION ---
    print("\n[5] DETAILED SECTION LOCATIONS:")
    
    # Key sections to find
    sections = {
        "Loans to Customers": r"(?i)loans\s+to\s+customers|loans\s+and\s+advances\s+to\s+customers|loans.*amortised\s+cost",
        "ECL/Impairment Overview": r"(?i)expected\s+credit\s+loss|credit\s+risk|impairment",
        "Staging Tables (Stage 1/2/3 same page)": r"(?i)stage\s+1.*stage\s+2.*stage\s+3",
        "Movement/Reconciliation": r"(?i)reconciliation|movement\s+in|opening\s+balance",
        "SICR": r"(?i)significant\s+increase\s+in\s+credit\s+risk|SICR",
        "Scenario Weights": r"(?i)scenario.*weight|probability|economic\s+scenario",
        "30 Days Past Due / Backstop": r"(?i)30\s+days\s+past\s+due|backstop",
        "Post-Model Adjustment": r"(?i)post.{0,2}model|PMA|overlay|macro.*adjustment",
        "Climate": r"(?i)climate.*risk|climate.*change",
    }
    
    section_hits = {}
    for section_name, pattern in sections.items():
        for page_idx, page in enumerate(pdf.pages):
            text = page.extract_text()
            if not text:
                continue
            if re.search(pattern, text):
                section_hits[section_name] = page_idx
                break
    
    for section, page_idx in sorted(section_hits.items(), key=lambda x: x[1]):
        print(f"  {section:45s}: PDF page {page_idx}")
    
    # --- TABLE EXTRACTION QUALITY (sample from staging/movement pages) ---
    print("\n[6] TABLE EXTRACTION QUALITY (sample pages):")
    
    # Pick key pages for table extraction
    test_pages = []
    if "Staging Tables (Stage 1/2/3 same page)" in section_hits:
        test_pages.append(section_hits["Staging Tables (Stage 1/2/3 same page)"])
    if "Movement/Reconciliation" in section_hits:
        test_pages.append(section_hits["Movement/Reconciliation"])
    
    # Also check pages around "Loans to Customers"
    if "Loans to Customers" in section_hits:
        test_pages.append(section_hits["Loans to Customers"])
    
    test_pages = sorted(set(test_pages))[:3]  # Limit to 3 pages
    
    for page_idx in test_pages:
        page = pdf.pages[page_idx]
        print(f"\n  --- PDF PAGE {page_idx} ---")
        
        text_sample = page.extract_text()
        if text_sample:
            print(f"  Text preview (first 400 chars):")
            print(f"    {text_sample[:400]}")
        
        tables = page.extract_tables()
        print(f"  Tables found: {len(tables) if tables else 0}")
        
        if tables:
            for t_idx, table in enumerate(tables[:2]):  # First 2 tables
                print(f"\n    Table {t_idx}:")
                print(f"      Rows: {len(table)}, Cols: {len(table[0]) if table else 0}")
                # Show first 3 rows
                for r_idx, row in enumerate(table[:3]):
                    row_preview = [str(cell)[:40] if cell else "" for cell in row]
                    print(f"      Row {r_idx}: {row_preview}")
    
    # --- UNIT DETECTION ---
    print("\n[7] MONETARY UNIT DETECTION:")
    unit_patterns = {
        r"£\s*m(?:illion)?": "£m / £ million",
        r"\$\s*m(?:illion)?": "$ million",
        r"EUR\s*m(?:illion)?": "EUR million",
        r"thousand": "thousands",
    }
    
    unit_hits = defaultdict(list)
    for page_idx, page in enumerate(pdf.pages[:50]):  # Check first 50 pages
        text = page.extract_text()
        if not text:
            continue
        
        for pattern, label in unit_patterns.items():
            if re.search(pattern, text, re.IGNORECASE):
                unit_hits[label].append(page_idx)
    
    for unit, pages in sorted(unit_hits.items()):
        unique = sorted(set(pages))[:3]
        print(f"  {unit:30s}: found on pages {unique}")

print("\n" + "=" * 80)
print("PROBE COMPLETE")
print("=" * 80)
