import sys
from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer
from langchain_text_splitters import RecursiveCharacterTextSplitter

DB_URL = "postgresql://revision:revision@localhost:5432/revision"

model = SentenceTransformer("BAAI/bge-small-en-v1.5")
splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)


conn = psycopg.connect(DB_URL, autocommit=True)
conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
register_vector(conn)
conn.execute("""
    CREATE TABLE IF NOT EXISTS contract_chunks (
        id        SERIAL PRIMARY KEY,
        source    TEXT,
        page      INT,
        content   TEXT,
        embedding vector(384)
    )
""")


def embed(texts):
    return model.encode(texts, normalize_embeddings=True)


# ---------- PART 1: one PDF -> chunks with page numbers ----------
def read_chunks(filename):
    reader = PdfReader(filename)
    chunks = []
    for i in range(len(reader.pages)):
        text = reader.pages[i].extract_text()
        text = text.replace("\x00", "")  # Postgres ఈ character ని save చేయలేదు
        for piece in splitter.split_text(text):
            chunks.append((i + 1, piece))  # (page number, text)
    return chunks


# ---------- PART 2: save all PDFs in the docs folder ----------
def ingest():
    total = 0
    for path in sorted(Path("docs").glob("*.pdf")):  # docs లో ప్రతి PDF
        source = path.name
        chunks = read_chunks(path)
        if len(chunks) == 0:
            print(source, "| no text found, skipped")
            continue

        texts = []
        for page, content in chunks:
            texts.append(content)
        vecs = embed(texts)

        with conn.transaction():
            conn.execute("DELETE FROM contract_chunks WHERE source = %s", (source,))
            for i in range(len(chunks)):
                page, content = chunks[i]
                conn.execute(
                    "INSERT INTO contract_chunks (source, page, content, embedding) VALUES (%s, %s, %s, %s)",
                    (source, page, content, vecs[i]),
                )

        print(source, "| chunks:", len(chunks))
        total = total + len(chunks)
    print("Total chunks saved:", total)


# ---------- PART 3: search ----------
def ask(question):
    question_vec = embed([question])[0]
    rows = conn.execute(
        """
        SELECT source, page, content, 1 - (embedding <=> %s) AS similarity
        FROM contract_chunks
        ORDER BY embedding <=> %s
        LIMIT 3
        """,
        (question_vec, question_vec),
    ).fetchall()

    print("Question:", question)
    for source, page, content, similarity in rows:
        print()
        print("Score:", round(similarity, 3), "|", source, "| page", page)
        print(content[:300])  # మొదటి 300 characters మాత్రమే


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "ingest":
        ingest()
    elif command == "ask":
        ask(sys.argv[2])
