"""
Deep Dive 3: compare 3 chunking strategies on resume.pdf

Strategies:
  1. Fixed size     - cut every N characters (with overlap)
  2. Sentences      - pack full sentences up to N characters
  3. By section     - one chunk per heading / job entry (structure-aware)

Run:  python chunk_compare.py
Needs: pip install pypdf fastembed numpy
"""

import re
from collections import Counter

import numpy as np
from fastembed import TextEmbedding
from pypdf import PdfReader

PDF_PATH = "resume.pdf"
model = TextEmbedding()  # BAAI/bge-small-en-v1.5 (384 numbers per text)

# A job entry line contains a date range like "02/2022 - 10/2022" or "02/2025 - Present"
DATE_RANGE = re.compile(r"\d{2}/\d{4}\s*-\s*(\d{2}/\d{4}|Present)")


# ======================================================================
# 1. Reading + cleaning
# ======================================================================
def read_lines(path: str) -> list[str]:
    """Read the PDF line by line (keeping line breaks, so we can find headings)."""
    lines = []
    for page in PdfReader(path).pages:
        for line in (page.extract_text() or "").splitlines():
            line = line.strip()
            if line:
                lines.append(line)
    return lines


def clean_lines(lines: list[str]) -> list[str]:
    """Remove repeated page headers, odd PDF symbols, broken hyphens, extra spaces."""
    counts = Counter(lines)
    cleaned = []
    for line in lines:
        if counts[line] > 1 and len(line) < 100:  # repeated page header/footer
            continue
        line = re.sub(r"[-]", "", line)  # odd PDF bullet symbols
        line = re.sub(r"(\w)- (\w)", r"\1-\2", line)  # "customer- verification"
        line = " ".join(line.split())  # extra spaces
        if line:
            cleaned.append(line)
    return cleaned


# ======================================================================
# 2. Strategy 1: fixed size (with the "no mid-word overlap" fix)
# ======================================================================
def chunk_text(text: str, chunk_size: int = 800, overlap: int = 150) -> list[str]:
    """Cut text into pieces of ~chunk_size characters, sharing ~overlap characters."""
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size

        # Don't END a chunk in the middle of a word: move back to the last space
        if end < len(text):
            last_space = text.rfind(" ", start, end)
            if last_space > start:
                end = last_space

        chunks.append(text[start:end].strip())
        if end >= len(text):
            break

        # FIX 2: don't START the next chunk in the middle of a word
        next_start = end - overlap
        space = text.find(" ", next_start)
        if space != -1 and space < end:
            next_start = space + 1

        start = next_start if next_start > start else end  # always move forward
    return chunks


# ======================================================================
# 3. Strategy 2: sentence-based
# ======================================================================
def chunk_by_sentences(text: str, max_chars: int = 800) -> list[str]:
    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks, current = [], ""
    for s in sentences:
        if current and len(current) + len(s) > max_chars:
            chunks.append(current.strip())
            current = ""
        current += s + " "
    if current.strip():
        chunks.append(current.strip())
    return chunks


# ======================================================================
# 4. Strategy 3: structure-aware (by section)
# ======================================================================
def is_heading(line: str) -> bool:
    """An ALL-CAPS line with at least 6 letters = a section heading."""
    letters = [c for c in line if c.isalpha()]
    return len(letters) >= 6 and line == line.upper()


def chunk_by_section(lines: list[str], max_chars: int = 1500) -> list[str]:
    sections, current = [], []
    for line in lines:
        starts_new = is_heading(line) or DATE_RANGE.search(line)  # heading or new job
        if starts_new and current:
            text = " ".join(current)
            # FIX 1: a heading on its own (e.g. "PROFESSIONAL EXPERIENCE")
            # is merged into the next section instead of becoming a tiny chunk
            if len(text) < 50:
                current.append(line)
                continue
            sections.append(text)
            current = []
        current.append(line)
    if current:
        sections.append(" ".join(current))

    # Safety: split sections that are too long for the embedding model
    final = []
    for s in sections:
        if len(s) > max_chars:
            # FIX 3: contextual header, so later pieces still say which section they belong to
            header = s[:60]
            pieces = chunk_text(s, chunk_size=max_chars, overlap=150)
            final.append(pieces[0])
            final.extend(f"{header} ... {p}" for p in pieces[1:])
        else:
            final.append(s)
    return final


# ======================================================================
# 5. Evaluation
# ======================================================================
# (question, a phrase that appears ONLY in the right section)
# If a phrase is not in your resume, change it to one that is.
TESTS = [
    ("What did he do at Respo Financial?", "Respo Financial"),
    ("Experience with message queues and event-driven systems", "EventBridge"),
    ("Where did he work on BigQuery replication?", "Datastream"),
    ("What is his education?", "Accounting"),
]


def cosine(a, b) -> float:
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def evaluate(name: str, chunks: list[str]) -> dict:
    print(f"\n--- {name} ---")
    vecs = list(model.embed(chunks))
    top1 = hit3 = 0
    top_scores = []

    for q, expected in TESTS:
        q_vec = list(model.embed([q]))[0]
        ranked = sorted(
            ((cosine(q_vec, v), c) for v, c in zip(vecs, chunks)), reverse=True
        )[:3]
        top_scores.append(ranked[0][0])

        is_top1 = expected.lower() in ranked[0][1].lower()
        is_hit3 = any(expected.lower() in c.lower() for _, c in ranked)
        top1 += is_top1
        hit3 += is_hit3

        mark = "OK " if is_top1 else ("~3 " if is_hit3 else "BAD")
        print(f"   {mark} {ranked[0][0]:.2f}  {q[:42]:42} -> {ranked[0][1][:45]}...")

    return {
        "name": name,
        "chunks": len(chunks),
        "avg_len": sum(len(c) for c in chunks) / len(chunks),
        "top1": top1,
        "hit3": hit3,
        "avg_score": float(np.mean(top_scores)),
    }


# ======================================================================
# 6. Run everything
# ======================================================================
if __name__ == "__main__":
    lines = clean_lines(read_lines(PDF_PATH))
    full_text = " ".join(lines)

    strategies = {
        "1. Fixed size": chunk_text(full_text, chunk_size=800, overlap=150),
        "2. Sentences": chunk_by_sentences(full_text),
        "3. By section": chunk_by_section(lines),
    }

    # Look at the sections first, to check the splitting makes sense
    print("Sections found by strategy 3:")
    for i, s in enumerate(strategies["3. By section"]):
        print(f"  [{i}] ({len(s)} chars) {s[:80]}...")

    # Per-question results for each strategy
    # OK  = right chunk is #1   |   ~3 = right chunk in top 3   |   BAD = not in top 3
    results = [evaluate(name, chunks) for name, chunks in strategies.items()]

    # Summary table
    n = len(TESTS)
    print(
        f"\n{'Strategy':<16} {'Chunks':>6} {'Avg chars':>9} {'Top-1':>7} {'Hit@3':>7} {'Avg score':>9}"
    )
    for r in results:
        print(
            f"{r['name']:<16} {r['chunks']:>6} {r['avg_len']:>9.0f} "
            f"{r['top1']:>5}/{n} {r['hit3']:>5}/{n} {r['avg_score']:>9.2f}"
        )
