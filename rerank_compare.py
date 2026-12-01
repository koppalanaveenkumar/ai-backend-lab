import asyncio
import asyncpg
from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder

PG_DSN = "postgresql://app:app@localhost:5432/ailab"
CANDIDATES = 8  # your resume has 8 chunks; in real apps this is ~20-50

embedder = TextEmbedding()
reranker = TextCrossEncoder(model_name="Xenova/ms-marco-MiniLM-L-6-v2")


def to_pg_vector(numbers) -> str:
    return "[" + ",".join(str(float(x)) for x in numbers) + "]"


async def main():
    conn = await asyncpg.connect(PG_DSN)
    while True:
        q = input("\nAsk (or 'exit'): ")
        if q == "exit":
            break

        # Stage 1: fast vector search (no threshold, get candidates)
        q_vec = to_pg_vector(list(embedder.embed((q)))[0])
        rows = await conn.fetch(
            """
            SELECT page, chunk_index, content,
                1 - (embedding <=> $1::vector) as similarity
            FROM doc_chunks
            ORDER BY embedding <=> $1::vector
            LIMIT $2
        """,
            q_vec,
            CANDIDATES,
        )

        # Stage 2: reranker reads question + each chunk TOGETHER
        scores = list(reranker.rerank(q, [r["content"] for r in rows]))

        print("\n  STAGE 1: vector order")
        for i, r in enumerate(rows, start=1):
            print(
                f"    #{i}  sim={r["similarity"]:.3f} p{r['page']}c{r['chunk_index']}  {r['content'][:55]}..."
            )

        print("\n  STAGE 2: reranked order")
        ranked = sorted(zip(scores, rows), key=lambda x: x[0], reverse=True)
        for i, (score, r) in enumerate(ranked, start=1):
            print(
                f"    #{i}  rerank={score:6.2f}  p{r['page']}c{r['chunk_index']}  {r['content'][:55]}..."
            )
    await conn.close()


asyncio.run(main())
