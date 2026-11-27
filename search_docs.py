import asyncio
import asyncpg
from fastembed import TextEmbedding

PG_DSN = "postgresql://app:app@localhost:5432/ailab"
MIN_SIMILARITY = 0.5     # start lower than Lesson 8, then adjust after seeing scores
TOP_K = 3

def to_pg_vector(numbers) -> str:
    return "[" + ",".join(str(float(x)) for x in numbers) + "]"

async def main():
    model = TextEmbedding()
    conn = await asyncpg.connect(PG_DSN)

    while True:
        q = input("\nAsk about your document (or 'exit'): ")
        if q == "exit":
            break
        q_vec = to_pg_vector(list(model.embed([q]))[0])

        rows = await conn.fetch("""
            SELECT source, page, chunk_index, content,
                1 - (embedding <=> $1::vector) AS similarity
            FROM doc_chunks
            WHERE 1 - (embedding <=> $1::vector) >= $2
            ORDER BY embedding <=> $1::vector
            LIMIT $3
        """, q_vec, MIN_SIMILARITY, TOP_K)

        if not rows:
            print(" No relevant answer found")

        for r in rows:
            print(f"\n  {r['similarity']:.2f}  [{r['source']}, page {r['page']}, chunk {r['chunk_index']}]")
            print(f"  {r['content'][:250]}...")
    await conn.close()

asyncio.run(main())
