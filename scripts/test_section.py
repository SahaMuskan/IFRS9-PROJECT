"""Quick tester: run one extractor on a PDF and print the result.
Usage: test_section.py <pdf> <core|staging|movement|model>
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ifrs9.pdfdoc import PdfDocument
from ifrs9.locate import ranked_pages

pdf, section = sys.argv[1], sys.argv[2]
doc = PdfDocument(pdf)
pages = ranked_pages(doc, section if section != "core" else "core", top_n=20)
print(f"{section} candidate pages:", pages[:15])

if section in ("core", "staging"):
    from ifrs9.extract_core import extract_core, select_core_table
    core_pages = ranked_pages(doc, "core", top_n=20)
    sel = select_core_table(doc, core_pages)
    print("selected core table at pdf_index:", sel[0] if sel else None)
    if section == "core":
        sec = extract_core(doc, core_pages, preselected=sel)
    else:
        from ifrs9.extract_staging import extract_staging
        sec = extract_staging(doc, core_pages, preselected=sel)
elif section == "movement":
    from ifrs9.extract_movement import extract_movement
    sec = extract_movement(doc, pages)
elif section == "model":
    from ifrs9.extract_model import extract_model
    sec = extract_model(doc, pages)

print(json.dumps(sec.to_dict(), indent=2, ensure_ascii=False, default=str))
doc.close()
