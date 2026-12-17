# pip install sentence-transformers numpy

import sys, time, string
import numpy as np

from sentence_transformers import SentenceTransformer

model = SentenceTransformer(
    "all-MiniLM-L6-v2"
)  # small free embedding model, 384 numbers


def embed(texts):
    return model.encode(
        texts, normalize_embeddings=True
    )  # list of texts -> list of vectors


def cosine(a, b):
    return float(
        np.dot(a, b)
    )  # vectors are normalized, so dot product = cosine similarity


# ---------- A: what does an embedding look like? ----------
def exp_a():
    for text in [
        "Hi",
        "My order arrived damaged and I want a refund because the box was crushed during delivery to Hyderabad.",
    ]:
        v = embed([text])[0]
        print(
            f"{len(text):>4} chars -> {len(v)} numbers | first 5: {np.round(v[:5], 3)}"
        )


# ---------- B: which meanings are close? ----------
def exp_b():
    question = "How do I get a refund?"
    question_vec = embed([question])[0]
    print("Question:", question)
    print()

    texts = [
        "I want my money back",
        "Refund policy for damaged items",
        "What's the weather in Hyderabad?",
        "Cricket score today",
        "How do I get a refund?",
    ]

    text_vecs = embed(texts)
    for i in range(len(texts)):
        score = cosine(question_vec, text_vecs[i])
        print("Score:", round(score, 3), "->", texts[i])


# ---------- C: keyword search vs meaning search ----------
DOCS = [
    "Refunds are issued for damaged items within 7 days of delivery.",
    "You can track your order from the My Orders page.",
    "Cash on delivery is available for orders below 5000 rupees.",
    "To change your delivery address, contact support before the item ships.",
    "We deliver to Hyderabad, Bengaluru and Chennai in 2-3 days.",
    "Reset your password using the Forgot Password link.",
    "Exchange is allowed for wrong size clothing within 10 days.",
    "Our support team is available 9 AM to 9 PM, Monday to Saturday.",
]

DOC_VECS = embed(DOCS)  # embed all docs ONCE at startup (real-world habit)


def keyword_search(query):
    query_words = query.lower().split()  # "My phone came" -> ["my", "phone", "came"]
    best_doc = None
    best_count = 0

    for doc in DOCS:
        doc_words = doc.lower().split()
        count = 0
        for word in query_words:
            if word in doc_words:  # same word found in this doc
                count = count + 1
        if count > best_count:  # remember the doc with most matching words
            best_count = count
            best_doc = doc

    return best_doc, best_count


def semantic_search(query, top_k=3, threshold=0.3):
    query_vec = embed([query])[0]
    results = []

    for i in range(len(DOCS)):
        score = cosine(query_vec, DOC_VECS[i])
        if score >= threshold:  # skip docs that are not related enough
            results.append((score, DOCS[i]))  # store score and doc together as a pair

    results.sort(reverse=True)  # highest score first
    return results[:top_k]  # keep only the best top_k


def exp_c(query):
    print("Query:", query)
    print()

    doc, count = keyword_search(query)
    print("KEYWORD search picked (matching words:", count, ")")
    print("     ", doc)
    print()

    print("SEMANTIC search top results:")
    results = semantic_search(query)
    if len(results) == 0:
        print("     Nothing related enough (all above threshold)")
    for score, doc in results:
        print("      Score:", round(score, 3), "->", doc)


# ---------- D: same input = same output? how fast? ----------
def exp_d():
    vec1 = embed(["I like biryani"])[0]
    vec2 = embed(["I like biryani"])[0]
    print(
        "Same vector both times?", np.allclose(vec1, vec2)
    )  # allclose = "are they equal?"

    sentences = []
    for i in range(100):
        sentences.append("Sentence number " + str(i) + "about orders and refunds")

    start = time.time()
    embed(sentences)  # all 100 in ONE call (a "batch")
    end = time.time()
    print("100 sentences took", round((end - start) * 1000), "ms")


# ---------- E: break it ----------
# ---------- E: break it ----------
def exp_e():
    short_doc = "Refunds are issued for damaged items within 7 days."
    long_doc = (
        short_doc
        + " Our company was founded in 2010 and has offices in many cities." * 10
    )

    tests = [
        ("Negation", "I love biryani", "I don't love biryani"),
        ("Telugu-English", "How do I get a refund?", "naaku refund kavali"),
        ("Telugu script", "How do I get a refund?", "నాకు డబ్బు తిరిగి కావాలి"),
        ("Short doc", "How do I get a refund?", short_doc),
        ("Long doc", "How do I get a refund?", long_doc),
    ]

    for label, text1, text2 in tests:
        vec1 = embed([text1])[0]
        vec2 = embed([text2])[0]
        print(label, "score:", round(cosine(vec1, vec2), 3))


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "A":
        exp_a()
    elif mode == "B":
        exp_b()
    elif mode == "C":
        if len(sys.argv) > 2:
            exp_c(sys.argv[2])
        else:
            exp_c("my phone came broken, can I get money back?")
    elif mode == "D":
        exp_d()
    elif mode == "E":
        exp_e()
