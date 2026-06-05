import pdfplumber

pdf_path = r"C:\Users\muskan.saha\Downloads\IFRS9_benchmarking\natwest-annual-report.pdf"

with pdfplumber.open(pdf_path) as pdf:
    print("=" * 100)
    print("TABLE EXTRACTION: PAGE 49 - ECL FLOW STATEMENT (Full)")
    print("=" * 100)
    
    page = pdf.pages[49]
    tables = page.extract_tables()
    
    if tables:
        table = tables[0]
        print(f"\nShape: {len(table)} rows x {len(table[0])} columns\n")
        
        for row_idx, row in enumerate(table):
            row_display = []
            for cell in row:
                cell_str = str(cell) if cell else ""
                cell_str = cell_str[:20].ljust(20)
                row_display.append(cell_str)
            print(f"{row_idx:2d} | " + " | ".join(row_display))

    print("\n" + "=" * 100)
    print("TABLE EXTRACTION: PAGE 42 - SCENARIO WEIGHTS & ECL (Full)")
    print("=" * 100)
    
    page = pdf.pages[42]
    tables = page.extract_tables()
    
    if tables:
        table = tables[0]
        print(f"\nShape: {len(table)} rows x {len(table[0])} columns\n")
        
        for row_idx, row in enumerate(table):
            row_display = []
            for cell in row:
                cell_str = str(cell) if cell else ""
                cell_str = cell_str[:20].ljust(20)
                row_display.append(cell_str)
            print(f"{row_idx:2d} | " + " | ".join(row_display))
