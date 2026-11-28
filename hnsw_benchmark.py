import asyncio
import time
import asyncpg

PG_DSN = "postgresql://app:app@localhost:5432/ailab"
N = 50_000          # number of vectors
TOP_K = 10

async def timed(conn, sql, *args, runs=3):
    """Run a query a few times and return (best time in ms, result ids)."""
    best = float("inf")
    for _ in range(runs):
        t = time.perf_counter()
        rows = await conn.fetch(sql, *args)
        best = min(best, (time.perf_counter() - t) * 1000)
    return best, [r["id"] for r in rows]

async def main():
    conn = await asyncpg.connect(PG_DSN)
    await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    await conn.execute("DROP TABLE IF EXISTS bench")
    await conn.execute("CREATE TABLE bench (id SERIAL PRIMARY KEY, embedding VECTOR(384))")

    # 1. Create N random 384-number vectors inside PostgreSQL
    t = time.perf_counter()
    await conn.execute(f"""
        INSERT INTO bench (embedding)
        SELECT (SELECT array_agg(random()) FROM generate_series(1, 384) WHERE g > 0)::vector
        FROM generate_series(1, {N}) AS g
    """)
    print(f"Inserted {N:,} vectors in {time.perf_counter() - t:.1f}s")

    # A random "question" vector
    q = await conn.fetchval(
        "SELECT (SELECT array_agg(random()) FROM generate_series(1, 384))::vector::text"
    )
    search_sql = f"SELECT id FROM bench ORDER BY embedding <=> $1::vector LIMIT {TOP_K}"

    # 2. EXACT search (no index yet): checks every row
    exact_ms, exact_ids = await timed(conn, search_sql, q)
    print(f"\nEXACT search (no index): {exact_ms:.1f} ms  (recall = 100% by definition)")

    # 3. Build the HNSW index
    await conn.execute("SET maintenance_work_mem = '512MB'")
    t = time.perf_counter()
    await conn.execute("CREATE INDEX bench_hnsw ON bench USING hnsw (embedding vector_cosine_ops)")
    await conn.execute("ANALYZE bench")
    print(f"HNSW index built in {time.perf_counter() - t:.1f}s")

    # 4. Check PostgreSQL really uses the index
    plan = await conn.fetch(f"EXPLAIN {search_sql}", q)
    print("\nQuery plan:", " | ".join(r[0].strip() for r in plan[:2]))

    # 5. HNSW search with different ef_search values
    print(f"\n{'ef_search':>10} {'time (ms)':>10} {'recall':>8}")
    for ef in [10, 40, 100, 200]:
        await conn.execute(f"SET hnsw.ef_search = {ef}")
        ms, ids = await timed(conn, search_sql, q)
        recall = len(set(ids) & set(exact_ids)) / TOP_K
        print(f"{ef:>10} {ms:>10.1f} {recall:>7.0%}")

    await conn.close()

asyncio.run(main())