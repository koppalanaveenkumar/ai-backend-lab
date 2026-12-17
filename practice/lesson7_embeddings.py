from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

model = SentenceTransformer("all-MiniLM-L6-v2")

sentences = [
    "I want my money back",
    "How do I get a refund?",
    "What is the cricket score today?",
]

embeddings = model.encode(sentences)

# print(embeddings.shape)
similarity = cosine_similarity([embeddings[0]], [embeddings[1]])

similarity_matrix = cosine_similarity(embeddings)

# print("similarity: ", similarity)

# print("similarity_matrix: ", similarity_matrix)

# Experiment 1: Model లోపల ఏమి జరుగుతుందో చూడండి
text = "I want my money back"

tokens = model.tokenizer.tokenize(text)
# print("Tokens: ", tokens)

# Generate embedding
embedding = model.encode(text)

# print("Embedding shape:", embedding.shape)
# print("First 10 values:", embedding[:10])

# Experiment 2: Semantic Search మనమే Implement చేద్దాం
# ఇప్పుడు Vector Database ఉపయోగించకుండా Python list‌లో documents ఉంచి search చేద్దాం.

documents = [
    "Customers can request a refund within 7 days.",
    "Users can reset passwords using email.",
    "Failed payments are automatically returned.",
    "Customers can check their transaction history.",
    "Refunds are credited to the original payment method.",
]

# Step 1: Convert documents into vectors
document_embeddings = model.encode(documents)


# Step 2: User query
query = "I want my money back"

# Step 3: Convert query into vector
query_embedding = model.encode([query])

import numpy as np

def cosine(a, b):
    return float(np.dot(a, b))
# Step 4: Compare query with all documents
scores = cosine_similarity(query_embedding, document_embeddings)[0]

# Step 5: Retrieve top 3 results
top_indices = scores.argsort()[::-1][:3]

for index in top_indices:
    print(f"Score: {scores[index]:.4f} |" f"Document: {documents[index]}")


import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

a = np.array([1, 0])
b = np.array([0.8, 0.6])

print(np.dot(a, b))
print(cosine_similarity([a], [b])[0][0])