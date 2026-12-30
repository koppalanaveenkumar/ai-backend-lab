import psycopg
from pgvector.psycopg import register_vector
from sentence_transformers import CrossEncoder, SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")
# reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L6-v2")
reranker = CrossEncoder("BAAI/bge-reranker-v2-m3")

conn = psycopg.connect(
    "postgresql://revision:revision@localhost:5432/revision", autocommit=True
)
register_vector(conn)


question = "Can I throw away the packing after delivery?"


vector = model.encode(question, normalize_embeddings=True)
sql = "SELECT content FROM lesson10_chunks ORDER BY embedding <=> %s LIMIT 20"
rows = conn.execute(sql, (vector,)).fetchall()

pairs = []
for row in rows:
    pairs.append([question, row[0]])

scores = reranker.predict(pairs)

result = []
for i in range(len(rows)):
    result.append([float(scores[i]), rows[i][0]])
result.sort(reverse=True)


print("BEFORE (search)")
for i in range(5):
    print(i + 1, rows[i][0])

print("AFTER (reranker)")
for i in range(5):
    print(i + 1, result[i][0], result[i][1])
