import asyncio
import asyncpg
from fastembed import TextEmbedding

PG_DSN = "postgresql://app:app@localhost:5432/ailab"
MIN_SIMILARITY = 0.6
TOP_K = 3

def to_pg_vector(numbers) -> str:
    return "[" + ",".join(str(float(x)) for x in numbers) + "]"

async def main():
    model = TextEmbedding()                 # SAME model as pg_load.py!
    conn = await asyncpg.connect(PG_DSN)

    while True:
        q = input("\nAsk a question (or 'exit'): ")
        if q == "exit":
            break

        # 1. Embed ONLY the question (the FAQs are already in the DB)
        q_vec = to_pg_vector(list(model.embed([q]))[0])

        # 2. Let PostgreSQL find the closest FAQs
        rows = await conn.fetch("""
            SELECT content,
                   1 - (embedding <=> $1::vector) AS similarity
            FROM faq
            WHERE 1 - (embedding <=> $1::vector) >= $2                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               
            ORDER BY embedding <=> $1::vector
            LIMIT $3
        """, q_vec, MIN_SIMILARITY, TOP_K)

        if not rows:
            print("  No relevant answer found")
        for r in rows:
            print(f"  {r['similarity']:.2f}  {r['content']}")

    await conn.close()

asyncio.run(main())