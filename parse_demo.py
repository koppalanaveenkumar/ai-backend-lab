import os, io, base64
import numpy as np
import pypdf, pdfplumber
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, Paragraph, Spacer
from PIL import Image, ImageDraw, ImageFont
from fastembed import TextEmbedding
from dotenv import load_dotenv

load_dotenv()

# Made-up data for the demo
ROWS = [
    ["Employee", "Role", "City", "Salary (INR)"],
    ["Ravi Kumar", "Backend Engineer", "Hyderabad", "18,00,000"],
    ["Sita Rao", "Data Analyst", "Bengaluru", "12,50,000"],
    ["Arjun Das", "DevOps Engineer", "Pune", "15,00,000"],
]


# ---------- 1. Build the two test PDFs ----------
def make_digital_pdf(path):
    styles = getSampleStyleSheet()
    table = Table(ROWS, style=[("GRID", (0, 0), (-1, -1), 0.5, colors.black)])
    SimpleDocTemplate(path, pagesize=A4).build(
        [Paragraph("Team Salary Report 2026", styles["Title"]), Spacer(1, 12), table]
    )


def make_scanned_pdf(path):
    img = Image.new("RGB", (1240, 600), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 28)
    except OSError:
        font = ImageFont.load_default()
    draw.text((60, 40), "Team Salary Report 2026", fill="black", font=font)
    for r, row in enumerate(ROWS):
        for c, cell in enumerate(row):
            draw.text((60 + c * 290, 140 + r * 60), cell, fill="black", font=font)
    img.save(path, "PDF")  # a PDF that is ONLY a picture → like a scan
    return img


# ---------- 2. Helpers ----------
def pypdf_text(path):
    return "\n".join(p.extract_text() or "" for p in pypdf.PdfReader(path).pages)


def to_markdown(table):
    header, *rows = table
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return "\n".join(lines + ["| " + " | ".join(r) + " |" for r in rows])


def to_row_sentences(table):
    header, *rows = table
    return [", ".join(f"{h}: {v}" for h, v in zip(header, row)) for row in rows]


emb = TextEmbedding(cache_dir=os.getenv("MODEL_CACHE", "models"))


def similarity(a, b):
    va, vb = list(emb.embed([a, b]))
    return float(np.dot(va, vb) / (np.linalg.norm(va) * np.linalg.norm(vb)))


# ---------- 3. Run ----------
make_digital_pdf("digital.pdf")
scan_img = make_scanned_pdf("scanned.pdf")

print("=== A. Plain extraction (pypdf) of the DIGITAL pdf ===")
plain = pypdf_text("digital.pdf")
print(plain)

print("\n=== B. Table-aware extraction (pdfplumber) ===")
with pdfplumber.open("digital.pdf") as pdf:
    table = pdf.pages[0].extract_tables()[0]
print(to_markdown(table))
print("\nRow sentences:")
sentences = to_row_sentences(table)
for s in sentences:
    print("  ", s)

print("\n=== C. Does it help retrieval? ===")
question = "What is Sita Rao's salary?"
plain_line = next(l for l in plain.splitlines() if "Sita" in l)
sita_sentence = next(s for s in sentences if "Sita" in s)
print(f"  plain line   : {similarity(question, plain_line):.3f}  ← {plain_line!r}")
print(
    f"  row sentence : {similarity(question, sita_sentence):.3f}  ← {sita_sentence!r}"
)

print("\n=== D. The SCANNED pdf ===")
scanned_text = pypdf_text("scanned.pdf")
print(f"  pypdf extracted {len(scanned_text.strip())} characters")
if len(scanned_text.strip()) < 20:
    print("  ⚠️  No text layer → this page needs OCR")

# ---------- 4. Optional: OCR with a vision-language model (NVIDIA) ----------
if os.getenv("NVIDIA_API_KEY"):
    from openai import OpenAI

    buf = io.BytesIO()
    scan_img.save(buf, "PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    client = OpenAI(
        base_url="https://integrate.api.nvidia.com/v1",
        api_key=os.environ["NVIDIA_API_KEY"],
    )
    r = client.chat.completions.create(
        model="nvidia/nemotron-3.5-super-vl-120b-a12b",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": "Transcribe this page. Return any table as a Markdown table. Output only the transcription.",
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{b64}"},
                    },
                ],
            }
        ],
        max_tokens=2000,
    )
    print("\n=== E. VLM OCR result ===")
    print(r.choices[0].message.content)
else:
    print("\n(Skipping E: add NVIDIA_API_KEY to .env to try VLM OCR)")
