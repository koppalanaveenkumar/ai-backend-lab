# pip install pgvector "psycopg[binary]"
import sys
import psycopg
import time
import numpy as np

from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

MODEL_NAME = "all-MiniLM-L6-v2"
model = SentenceTransformer(MODEL_NAME)


conn = psycopg.connect(
    "postgresql://revision:revision@localhost:5432/revision", autocommit=True
)
conn.execute(
    "CREATE EXTENSION IF NOT EXISTS vector"
)  # turn on pgvector (once per database)

register_vector(conn)  # Python <-> Postgres vectors


conn.execute("""
    CREATE TABLE IF NOT EXISTS faq_docs (
        id          SERIAL PRIMARY KEY,
        content     TEXT NOT NULL,
        category    TEXT,
        model_name  TEXT,
        embedding   vector(384)
    )
""")

# each item = (text, category)
DOCS = [
    ("Refunds are issued for damaged items within 7 days of delivery.", "returns"),
    ("You can track your order from the My Orders page.", "orders"),
    ("Cash on delivery is available for orders below 5000 rupees.", "payment"),
    (
        "To change your delivery address, contact support before the item ships.",
        "orders",
    ),
    ("We deliver to Hyderabad, Bengaluru and Chennai in 2-3 days.", "delivery"),
    ("Reset your password using the Forgot Password link.", "account"),
    ("Exchange is allowed for wrong size clothing within 10 days.", "returns"),
    ("Our support team is available 9 AM to 9 PM, Monday to Saturday.", "support"),
]


def embed(texts):
    return model.encode(texts, normalize_embeddings=True)


# ---------- A: store docs in Postgres (embed ONCE) ----------
def exp_a():
    conn.execute("TRUNCATE faq_docs")  # empty the table so we start fresh

    texts = []
    for text, category in DOCS:
        texts.append(text)
    vecs = embed(texts)  # one batch call for all docs

    for i in range(len(DOCS)):
        text, category = DOCS[i]
        conn.execute(
            "INSERT INTO faq_docs (content, category, model_name, embedding) VALUES (%s, %s, %s, %s)",
            (text, category, MODEL_NAME, vecs[i]),
        )

    count = conn.execute("SELECT COUNT(*) FROM faq_docs").fetchone()[0]
    print("Rows stored:", count)


# ---------- search: embed ONLY the query, let Postgres find nearest ----------
def search(query, top_k=3, category=None):
    query_vec = embed([query])[0]

    if category is None:
        sql = """
            SELECT content, category, embedding <=> %s AS distance
            FROM faq_docs
            ORDER BY embedding <=> %s < 0.7
            LIMIT %s
        """
        params = (query_vec, query_vec, top_k)
    else:
        sql = """
            SELECT content, category, embedding <=> %s AS distance
            FROM faq_docs
            WHERE category = %s
            ORDER BY embedding <=> %s
            LIMIT %s
        """
        params = (query_vec, category, query_vec, top_k)

    return conn.execute(sql, params).fetchall()


# ---------- B: search ----------
def exp_b(query):
    print("Query:", query)
    print()
    for content, category, distance in search(query):
        print(
            "Distance:",
            round(distance, 3),
            "| Similarity:",
            round(1 - distance, 3),
            "|",
            category,
            "->",
            content,
        )


# ---------- C: filter + search ----------
def exp_c():
    query = "I want to send it back"

    print("Query:", query)
    print()
    print("NO filter:")
    for content, category, distance in search(query):
        print("  ", round(distance, 3), "|", category, "->", content)

    print()
    print("Filter category = 'return':")
    for content, category, distance in search(query, category="returns"):
        print("  ", round(distance, 3), "|", category, "->", content)

    print()
    print("Filter category = 'payment':")
    for content, category, distance in search(query, category="payment"):
        print("  ", round(distance, 3), "|", category, "->", content)


# ---------- D: index (HNSW) on 20,000 vectors ----------
def run_query(query_vec):
    total = 0
    for i in range(10):  # run 10 times, take the average
        start = time.time()
        rows = conn.execute(
            "SELECT id FROM bench_vectors ORDER BY embedding <=> %s LIMIT 5",
            (query_vec,),
        ).fetchall()
        total = total + (time.time() - start)

    ids = []
    for row in rows:
        ids.append(row[0])
    return ids, round(total / 10 * 1000, 2)  # average in ms


def show_plan(query_vec):
    plan = conn.execute(
        "EXPLAIN SELECT id FROM bench_vectors ORDER BY embedding <=> %s LIMIT 5",
        (query_vec,),
    ).fetchall()
    for row in plan:
        print("   PLAN:", row[0][:90])


def random_vector():
    v = np.random.rand(384).astype(np.float32) - 0.5  # 384 random numbers
    return v / np.linalg.norm(v)  # normalize: length 1


def exp_d():
    conn.execute(
        "CREATE TABLE IF NOT EXISTS bench_vectors (id SERIAL PRIMARY KEY, embedding vector(384))"
    )

    count = conn.execute("SELECT COUNT(*) FROM bench_vectors").fetchone()[0]
    if count < 20000:
        print("Inserting 20,000 random vectors (one time only, please wait)...")
        conn.execute("TRUNCATE bench_vectors")
        rows = []
        for i in range(20000):
            rows.append((random_vector(),))
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO bench_vectors (embedding) VALUES (%s)", rows)

    print("Rows:", conn.execute("SELECT COUNT(*) FROM bench_vectors").fetchone()[0])
    print()

    query_vec = random_vector()

    # ----- WITHOUT index -----
    conn.execute("DROP INDEX IF EXISTS bench_hnsw_idx")
    ids_exact, ms = run_query(query_vec)
    print("WITHOUT index:", ms, "ms")
    show_plan(query_vec)
    print()

    # ----- build the index -----
    start = time.time()
    conn.execute(
        "CREATE INDEX bench_hnsw_idx ON bench_vectors USING hnsw (embedding vector_cosine_ops)"
    )
    print("Index built in", round(time.time() - start, 1), "seconds")
    print()

    # ----- WITH index -----
    ids_index, ms = run_query(query_vec)
    print("WITH index:", ms, "ms")
    show_plan(query_vec)
    print()

    print("Top 5 without index:", ids_exact)
    print("Top 5 with index:   ", ids_index)
    print("Same results?", ids_exact == ids_index)


# ---------- E: break it ----------
def overlap(ids1, ids2):
    same = 0
    for x in ids2:
        if x in ids1:
            same = same + 1
    return same


def exp_e():
    query_vec = random_vector()

    # 1) exact answer: tell Postgres NOT to use the index
    conn.execute("SET enable_indexscan = off")
    ids_exact, ms = run_query(query_vec)
    print("EXACT (no index):", ms, "ms")
    conn.execute("SET enable_indexscan = on")
    print()

    # 2) index with different ef_search values
    for ef in [40, 100, 400]:
        conn.execute("SET hnsw.ef_search = " + str(ef))
        ids_index, ms = run_query(query_vec)
        print(
            "ef_search =",
            ef,
            "|",
            ms,
            "ms | matching:",
            overlap(ids_exact, ids_index),
            "out of 5",
        )
    conn.execute("RESET hnsw.ef_search")
    print()

    # 3) wrong distance operator: index is cosine, query uses <-> (L2 distance)
    print("Query with <-> instead of <=> :")
    plan = conn.execute(
        "EXPLAIN SELECT id FROM bench_vectors ORDER BY embedding <-> %s LIMIT 5",
        (query_vec,),
    ).fetchall()
    for row in plan:
        print("   PLAN:", row[0][:90])


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "A":
        exp_a()
    elif mode == "B":
        if len(sys.argv) > 2:
            exp_b(sys.argv[2])
        else:
            exp_b("my phone came broken, can I get money back?")
    elif mode == "C":
        exp_c()
    elif mode == "D":
        exp_d()
    elif mode == "E":
        exp_e()
