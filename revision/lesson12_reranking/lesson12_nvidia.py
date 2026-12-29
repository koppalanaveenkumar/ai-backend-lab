import os
import requests
from dotenv import load_dotenv

import psycopg
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

load_dotenv()

model = SentenceTransformer("all-MiniLM-L6-v2")

conn = psycopg.connect(
    "postgresql://revision:revision@localhost:5432/revision", autocommit=True
)
register_vector(conn)


question = "Can I throw away the packing after delivery?"


vector = model.encode(question, normalize_embeddings=True)
sql = "SELECT content FROM lesson10_chunks ORDER BY embedding <=> %s LIMIT 20"
rows = conn.execute(sql, (vector,)).fetchall()

passages = []
for row in rows:
    passages.append({"text": row[0]})

name = "nvidia/nemotron-3.5-rerank-1b"
url = "https://ai.api.nvidia.com/v1/retrieval/" + name + "/reranking"

headers = {
    "Authorization": "Bearer " + os.environ["NVIDIA_API_KEY"],
    "Accept": "application/json",
}
body = {"model": name, "query": {"text": question}, "passages": passages}

response = requests.post(url, headers=headers, json=body, timeout=90)
print("Status:", response.status_code)
data = response.json()

results = []
for item in data["rankings"]:
    results.append([item["logit"], rows[item["index"]][0]])
results.sort(reverse=True)

print("BEFORE (search)")
for i in range(5):
    print(i + 1, rows[i][0])

print("AFTER (reranker)")
for i in range(5):
    print(i + 1, results[i][0], results[i][1])
