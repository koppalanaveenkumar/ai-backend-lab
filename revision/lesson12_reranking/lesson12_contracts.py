import time
import psycopg
from pgvector.psycopg import register_vector
from sentence_transformers import CrossEncoder, SentenceTransformer

model = SentenceTransformer("BAAI/bge-small-en-v1.5")
reranker = CrossEncoder("BAAI/bge-reranker-v2-m3")
conn = psycopg.connect(
    "postgresql://revision:revision@localhost:5432/revision", autocommit=True
)
register_vector(conn)


question = "What is the date of this agreements"
vector = model.encode(question, normalize_embeddings=True)
sql = "SELECT content FROM contract_chunks WHERE source = 'contract_1.pdf' ORDER BY embedding <=> %s LIMIT 20"
rows = conn.execute(sql, (vector,)).fetchall()
print("Chunks:", len(rows))


pairs = []
for row in rows:
    pairs.append([question, row[0]])

start = time.perf_counter()
scores = reranker.predict(pairs)
print("Rerank seconds:", time.perf_counter() - start)

result = []
for i in range(len(rows)):
    result.append([float(scores[i]), rows[i][0]])
result.sort(reverse=True)


def show(name: str, chunks: list[str]):
    print(name)
    for i in range(len(chunks)):
        text = chunks[i].replace("\n", " ")
        if "May 1, 2012" in text:
            print("Correct date at rank:", i + 1)
    print("Top chunk:", chunks[0][:200])


before = []
for row in rows:
    before.append(row[0])
after = []
for item in result:
    after.append(item[1])

show("BEFORE", before)
show("AFTER", after)
