# pip install pgvector "psycopg[binary]"
import sys
import psycopg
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
            ORDER BY embedding <=> %s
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


if __name__ == "__main__":
    # mode = sys.argv[1]
    # if mode == "A":
    #     exp_a()
    # elif mode == "B":
    #     if len(sys.argv) > 2:
    #         exp_b(sys.argv[2])
    #     else:
    #         exp_b("my phone came broken, can I get money back?")
    exp_b("my phone came broken, can I get money back?")
