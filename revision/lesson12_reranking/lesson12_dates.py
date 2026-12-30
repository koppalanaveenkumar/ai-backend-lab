import time
from sentence_transformers import CrossEncoder, SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")
reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L6-v2")

chunks = [
    "This Agreement replaces the earlier Distribution Agreement dated March 3, 2009 between the parties.",
    "This Distribution Agreement is entered into as of May 1, 2012 by and between Alpha Foods and Beta Traders.",
    "This Agreement was amended on July 15, 2014 to add two new territories.",
    "The agreement will end five years after the date it was signed, unless renewed.",
    "Either party may terminate this Agreement by giving 60 days written notice.",
    "Payment is due within 30 days of the invoice date.",
]
question = "When did this agreement start?"

question_vector = model.encode(question, normalize_embeddings=True)
chunk_vectors = model.encode(chunks, normalize_embeddings=True)
search_scores = chunk_vectors @ question_vector

pairs = []
for chunk in chunks:
    pairs.append([question, chunk])
start = time.perf_counter()
rerank_scores = reranker.predict(pairs)
print("Rerank seconds:", time.perf_counter() - start)


def show(name: str, scores):
    print(name)
    results = []
    for i in range(len(chunks)):
        results.append([float(scores[i]), chunks[i]])
    results.sort(reverse=True)
    for score, chunk in results:
        print(score, chunk)


show("BEFORE (search)", search_scores)
show("AFTER (reranker)", rerank_scores)
