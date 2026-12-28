import psycopg
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")
conn = psycopg.connect(
    "postgresql://revision:revision@localhost:5432/revision", autocommit=True
)
conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
register_vector(conn)

CHUNKS = [
    "Refunds are issued for damaged items within 7 days of delivery.",
    "Order A-1042 was delivered on 5 December and paid by UPI.",
    "Order A-1024 was cancelled by the customer before delivery.",
    "Error code E-4031 means the bank declined the payment.",
    "Error code E-4013 means the login session has expired.",
    "The X200 charger supports 65 watt fast charging.",
    "The X300 charger supports 100 watt fast charging.",
    "Exchange is allowed for wrong size clothing within 10 days.",
    "Please keep the original box until the pickup is done.",
    "Our support team is available from 9 AM to 9 PM.",
]

for number in range(2001, 2301):
    CHUNKS.append(
        "Order A-" + str(number) + " was delivered on 5 December and paid by UPI."
    )
conn.execute("DROP TABLE IF EXISTS lesson10_chunks")
conn.execute(
    "CREATE TABLE lesson10_chunks (id SERIAL PRIMARY KEY, content TEXT, embedding vector(384))"
)

vecs = model.encode(CHUNKS, normalize_embeddings=True)
for i in range(len(CHUNKS)):
    conn.execute(
        "INSERT INTO lesson10_chunks (content, embedding) VALUES (%s, %s)",
        (CHUNKS[i], vecs[i]),
    )

print("Chunks saved:", len(CHUNKS))
