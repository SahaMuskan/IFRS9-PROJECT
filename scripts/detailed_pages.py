import pdfplumber
import re

pdf_path = r"C:\Users\muskan.saha\Downloads\IFRS9_benchmarking\natwest-annual-report.pdf"

with pdfplumber.open(pdf_path) as pdf:
    print("=" * 80)
    print("ECL SECTION PAGES DETAILED")
    print("=" * 80)
    
    for page_idx in [38, 39, 40, 41, 42, 49]:
        if page_idx >= len(pdf.pages):
            continue
        
        page = pdf.pages[page_idx]
        text = page.extract_text()
        
        print(f"\nPAGE {page_idx}:")
        print("-" * 80)
        
        # Show last 5 lines (likely to have folio)
        lines = text.split('\n')
        print("Last 5 lines (folio area):")
        for line in lines[-5:]:
            print(f"  |{line}|")
        
        # Show first 10 lines (headers)
        print("\nFirst 10 lines (headers):")
        for line in lines[:10]:
            if line.strip():
                print(f"  {line[:80]}")
        
        # Unit detection
        unit_match = re.search(r"(£m|GBP.*million|all.*figures.*(?:£|GBP))", text, re.IGNORECASE)
        if unit_match:
            print(f"\nUnit: {unit_match.group(0)[:60]}")
        
        # Table count
        tables = page.extract_tables()
        print(f"Tables: {len(tables)}")

