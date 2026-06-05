"""Print words (text,x0,x1,top) in the header region of a page to design
stage-column mapping."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ifrs9.pdfdoc import PdfDocument

pdf, idx = sys.argv[1], int(sys.argv[2])
top_max = float(sys.argv[3]) if len(sys.argv) > 3 else 330.0
doc = PdfDocument(pdf)
words = doc.page_words(idx)
for w in sorted(words, key=lambda w: (round(w["top"], 0), w["x0"])):
    if w["top"] <= top_max:
        print(f"top={w['top']:6.1f} x0={w['x0']:6.1f} x1={w['x1']:6.1f}  {w['text']!r}")
doc.close()
