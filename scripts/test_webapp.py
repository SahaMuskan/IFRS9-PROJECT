"""Exercise the Flask app end-to-end via the in-process test client."""
import sys, os, time, io, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "webapp"))
import app as webapp

pdf = os.path.join(ROOT, "Barclays-Bank-UK-PLC-Annual-Report-2025.pdf")
c = webapp.app.test_client()

r = c.get("/")
print("GET / ->", r.status_code, "has-howitworks:", b"How it works" in r.data)

with open(pdf, "rb") as f:
    data = {"pdfs": (io.BytesIO(f.read()), os.path.basename(pdf))}
    r = c.post("/upload", data=data, content_type="multipart/form-data")
print("POST /upload ->", r.status_code, "location:", r.headers.get("Location"))
job = re.search(r"job=([0-9a-f]+)", r.headers.get("Location", "")).group(1)

r = c.get(f"/report?job={job}")
print("GET /report ->", r.status_code)

for _ in range(120):
    j = c.get(f"/api/job/{job}").get_json()
    if j["status"] in ("done", "error"):
        break
    time.sleep(2)
print("job status:", j["status"], "firms:", [(f["slug"], f["name"]) for f in j["firms"]])

slug = j["firms"][0]["slug"]
for sec in ("core", "staging", "movement", "model", "notes"):
    rr = c.get(f"/api/section/{job}/{slug}/{sec}").get_json()
    html = rr["html"]
    print(f"  section {sec}: {len(html)} chars",
          "| has 217,486" if "217,486" in html else "")

r = c.get(f"/download/{job}")
print("GET /download ->", r.status_code, "is-pdf:", r.data[:4] == b"%PDF", "bytes:", len(r.data))
