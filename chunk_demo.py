from pypdf import PdfReader

def read_pdf(path: str) -> list[dict]:
    """Return a list of pages: [{'page': 1, 'text': '...'}, ...]"""
    reader = PdfReader(path)
    pages = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        text = " ".join(text.split())       # clean up extra spaces and line breaks
        pages.append({"page": page_number, "text": text})
    return pages

def chunk_text(text: str, chunk_size: int = 800, overlap: int = 0) -> list[str]:
    """Cut text into pieces of ~chunk_size characters, sharing `overlap` characters."""
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        # Don't cut in the middle of a word: move back to the last space
        if end < len(text):
            last_space = text.rfind(" ", start, end)
            if last_space > start:
                end = last_space
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        next_start = end - overlap
        start = next_start if next_start > start else end # always move forward
    return chunks


if __name__ == "__main__":
    pages = read_pdf("resume.pdf")
    print(f"Pages found: {len(pages)}\n")

    for p in pages:
        print(f"===== PAGE {p['page']} ({len(p['text'])} characters) =====")
        chunks = chunk_text(p["text"])
        for i, c in enumerate(chunks):
            print(f"\n--- chunk {i} ({len(c)} chars) ---")
            print(c[:200], "...")          # show the first 200 characters
        print()
