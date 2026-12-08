import os, sys, time, httpx

API = os.getenv("API_URL", "http://localhost:8000")
PDF = "evals/fixtures/resume.pdf"

client = httpx.Client(timeout=60)
token = client.post(f"{API}/login", json={"email": "naveen@example.com"}).json()["access_token"]
headers = {"Authorization": f"Bearer {token}"}

# 1. upload (same as the UI does)
with open(PDF, "rb") as f:
    r = client.post(f"{API}/documents", headers=headers,
                    files={"file": ("resume.pdf", f, "application/pdf")},
                    data={"visibility": "private"})
r.raise_for_status()
doc = r.json()
doc_id = doc.get("id") or doc.get("document_id")
print("uploaded:", doc)

# 2. wait for the worker to finish (queued → processing → ready)
for _ in range(60):
    status = client.get(f"{API}/documents/{doc_id}", headers=headers).json()["status"]
    print("status:", status)
    if status == "ready":
        sys.exit(0)
    if status == "failed":
        sys.exit(1)
    time.sleep(3)

print("timed out waiting for the worker")
sys.exit(1)