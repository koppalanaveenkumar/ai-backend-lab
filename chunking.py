import re
from collections import Counter

from pypdf import PdfReader

# A job entry line contains a date range like "02/2022 - 10/2022" or "02/2025 - Present"
DATE_RANGE = re.compile(r"\d{2}/\d{4}\s*-\s*(\d{2}/\d{4}|Present)")


def read_lines_with_pages(path: str) -> list[tuple[int, str]]:
    """Every non-empty line, with its page number: [(1, 'EDUCATION'), ...]"""
    out = []
    for page_no, page in enumerate(PdfReader(path).pages, start=1):
        for line in (page.extract_text() or "").splitlines():
            line = line.strip()
            if line:
                out.append((page_no, line))
    return out


def clean_lines_with_pages(items: list[tuple[int, str]]) -> list[tuple[int, str]]:
    counts = Counter(line for _, line in items)
    cleaned = []
    for page, line in items:
        if counts[line] > 1 and len(line) < 100:        # repeated page header/footer
            continue
        line = re.sub(r"[\uf000-\uf8ff]", "", line)      # odd PDF bullet symbols
        line = re.sub(r"(\w)- (\w)", r"\1-\2", line)     # "customer- verification"
        line = " ".join(line.split())
        if line:
            cleaned.append((page, line))
    return cleaned


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 150) -> list[str]:
    """Fixed-size fallback, used only for sections that are too long."""
    chunks, start = [], 0
    while start < len(text):
        end = start + chunk_size
        if end < len(text):
            last_space = text.rfind(" ", start, end)
            if last_space > start:
                end = last_space
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        next_start = end - overlap
        space = text.find(" ", next_start)
        if space != -1 and space < end:
            next_start = space + 1
        start = next_start if next_start > start else end
    return chunks


def is_heading(line: str) -> bool:
    letters = [c for c in line if c.isalpha()]
    return len(letters) >= 6 and line == line.upper()


def chunk_by_section_with_pages(items: list[tuple[int, str]], max_chars: int = 1500) -> list[tuple[int, str]]:
    """One chunk per section/job: [(start_page, text), ...]"""
    sections, current, start_page = [], [], None
    for page, line in items:
        starts_new = is_heading(line) or DATE_RANGE.search(line)
        if starts_new and current:
            text = " ".join(current)
            if len(text) < 50:                 # heading on its own → merge into this section
                current.append(line)
                continue
            sections.append((start_page, text))
            current = []
        if not current:
            start_page = page                  # remember where this section starts
        current.append(line)
    if current:
        sections.append((start_page, " ".join(current)))

    # Split sections that are too long, keeping a contextual header on later pieces
    final = []
    for page, s in sections:
        if len(s) > max_chars:
            header = s[:60]
            pieces = chunk_text(s, chunk_size=max_chars, overlap=150)
            final.append((page, pieces[0]))
            final.extend((page, f"{header} ... {p}") for p in pieces[1:])
        else:
            final.append((page, s))
    return final