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

tests = [
    ["Can I throw away the packing after delivery?", "original box"],
    ["My payment did not go through, why?", "E-4031"],
    ["I was logged out suddenly, what happened?", "E-4013"],
    ["Can I call you at 10 at night?", "9 AM to 9 PM"],
    ["The shirt is too big, what can I do?", "wrong size"],
]


def find_rank(chunks: list[str], word: str):
    for i in range(len(chunks)):
        if word in chunks[i]:
            return i + 1
    return 0


sql = "SELECT content FROM lesson10_chunks ORDER BY embedding <=> %s LIMIT 20"

for question, word in tests:
    vector = model.encode(question, normalize_embeddings=True)
    before = []
    pairs = []
    for row in conn.execute(sql, (vector,)).fetchall():
        before.append(row[0])
        pairs.append([question, row[0]])

    scores = reranker.predict(pairs)
    results = []
    for i in range(len(before)):
        results.append([float(scores[i]), before[i]])
    results.sort(reverse=True)

    after = []
    for item in results:
        after.append(item[1])
    print(question)
    print("Before:", find_rank(before, word), "After:", find_rank(after, word))
