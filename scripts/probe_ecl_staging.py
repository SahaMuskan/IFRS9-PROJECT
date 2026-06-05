# coding: utf-8
import pdfplumber

pdf_path = r"C:\Users\muskan.saha\Downloads\IFRS9_benchmarking\SantanderUKplc2025AnnualReport.pdf"
pdf = pdfplumber.open(pdf_path)

print("=" * 100)
print("ECL STAGING AND MOVEMENT TABLES - DETAILED PAGES")
print("=" * 100)

# Based on earlier scan: ecl_section: 52-177, staging: 11-205, movement: 8-204
# Look for actual data tables around pages 60-100 and 100-160

detailed_pages = [57, 60, 70, 80, 85, 90, 95, 105, 115, 125, 135, 145, 155, 165, 175]

for page_num in detailed_pages:
    if page_num >= len(pdf.pages):
        continue
    
    page = pdf.pages[page_num]
    text = page.extract_text() or ""
    tables = page.extract_tables()
    
    # Check if this is likely ECL/staging content
    text_lower = text.lower()
    is_ecl_page = any(x in text_lower for x in ["ecl", "expected credit loss", "impairment", "stage"])
    
    if is_ecl_page and len(tables) > 0:
        print(f"\n{'=' * 100}")
        print(f"PAGE {page_num} - ECL/STAGING CONTENT")
        print(f"{'=' * 100}")
        
        # Show text context
        lines = text.split('\n')[:12]
        print("TEXT (first 12 lines):")
        for line in lines:
            if line.strip():
                print(f"  {line[:95]}")
        
        print(f"\nTABLES FOUND: {len(tables)}")
        
        # Show each table
        for t_idx, table in enumerate(tables):
            if not table or len(table) == 0:
                continue
            
            num_rows = len(table)
            num_cols = max(len(row) for row in table if row) if table else 0
            
            print(f"\n  TABLE {t_idx}: {num_rows} rows x {num_cols} cols")
            
            # Show all rows (up to 12)
            for r_idx in range(min(12, num_rows)):
                row = table[r_idx]
                print(f"    R{r_idx:2d}: {row}")
            
            if num_rows > 12:
                print(f"    ... ({num_rows - 12} more rows)")

pdf.close()
print("\n" + "=" * 100)
print("COMPLETE")
print("=" * 100)
