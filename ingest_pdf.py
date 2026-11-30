import asyncio
import sys
import asyncpg
from fastembed import TextEmbedding
from chunk_demo import read_pdf, chunk_text

PG_DSN = "postgresql://app:app@localhost:5432/ailab"


def to_pg_vector(numbers) -> str:
    return "[" + ",".join(str(float(x)) for x in numbers) + "]"


async def main(path: str):
    model = TextEmbedding()
    conn = await asyncpg.connect(PG_DSN)

    await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS doc_chunks (
            id          SERIAL PRIMARY KEY,
            source      TEXT NOT NULL,          -- file name
            page        INT NOT NULL,           -- page number
            chunk_index INT NOT NULL,           -- position within the page
            content     TEXT NOT NULL,
            embedding   VECTOR(384) NOT NULL,
            UNIQUE(source, page, chunk_index)   -- no duplicates if re-run
        )
    """)

    # 1. Read + chunk, keeping metadata for each chunk
    records = []
    for p in read_pdf(path):
        for i, chunk in enumerate(chunk_text(p["text"])):
            records.append({"page": p["page"], "chunk_index": i, "content": chunk})

    # 2. Embed all chunks
    vectors = list(model.embed([r["content"] for r in records]))

    # 3. Save each chunk with its embedding + metadata
    for r, vec in zip(records, vectors):
        await conn.execute(
            """INSERT INTO doc_chunks (source, page, chunk_index, content, embedding)
               VALUES ($1, $2, $3, $4, $5::vector)
               ON CONFLICT (source, page, chunk_index) DO NOTHING""",
            path,
            r["page"],
            r["chunk_index"],
            r["content"],
            to_pg_vector(vec),
        )
    count = await conn.fetchval(
        "SELECT count(*) FROM doc_chunks WHERE source = $1", path
    )
    print(f"{path}: {count} chunks stored")
    await conn.close()


asyncio.run(main(sys.argv[1]))
