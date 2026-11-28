import numpy as np
from fastembed import TextEmbedding

model = TextEmbedding()     # default: BAAI/bge-small-en-v1.5

sentences = [
    "How do I get my money back?",
    "Refund request for my order",
    "My app keeps crashing",
    "The application closes suddenly",
    "What's the weather in Hyderabad?",
    "dog bites man",
    "man bites dog",
]

vectors = list(model.embed(sentences))

print("Numbers per sentence:", len(vectors[0]))
print("First 5 numbers of sentence 1:", vectors[0][:5])

def cosine(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

print("\n--- Similarity scores (higher = more similar) ---")
for i in range(len(sentences)):
    for j in range(i + 1, len(sentences)):
        score = cosine(vectors[i], vectors[j])
        print(f"{score:.2f}  {sentences[i][:32]:32} <-> {sentences[j]}")