import numpy as np
from fastembed import TextEmbedding

model = TextEmbedding()

FAQ = [
    "Refunds are processed within 5-7 working days.",
    "You can reset your password from the login screen using 'Forgot password'.",
    "KYC verification requires a PAN card and Aadhaar.",
    "UPI payments may fail if your bank server is down.",
    "To close your account, contact support with your registered email.",
    "The app supports dark mode in Settings > Appearance.",
    "Transaction limits are Rs 1 lakh per day for UPI.",
    "If money is deducted but payment failed, it is auto-reversed within 48 hours.",
]

MIN_SCORE = 0.6

# Step 1: embed all FAQ entries ONCE (in real apps, stored in a database)
faq_vectors = list(model.embed(FAQ))

def cosine(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

# Step 2: embed the question and find the closest FAQ entries
def search(query: str, top_k: int = 3):
    q_vec = list(model.embed([query]))[0]
    scored = [(cosine(q_vec, v), text) for v, text in zip(faq_vectors, FAQ)]
    scored.sort(reverse=True)
    return [(s, t) for s, t in scored[:top_k] if s >= MIN_SCORE]

# Simple keyword search, for comparison
def keyword_search(query: str):
    words = set(query.lower().split())
    return [t for t in FAQ if words & set(t.lower().split())]

while True:
    q = input("\nAsk a question (or 'exit'): ")
    if q == "exit":
        break
    results = search(q)
    print("\nSemantic search:")
    if not results:
        print("  No relevant answer found")
    for score, text in results:
        print(f"  {score:.2f}   {text}")
    print("Keyword search:", keyword_search(q) or "nothing found")
