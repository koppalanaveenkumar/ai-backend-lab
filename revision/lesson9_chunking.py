import sys
import numpy as np
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")

# One long policy document. Blank line = new paragraph.
DOC = """ShopEasy was started in Hyderabad in 2015. We sell phones, clothes, shoes and home items. Our main office is in Madhapur and we have more than 500 employees across India.

Orders are packed at our warehouse within 24 hours. We deliver to Hyderabad, Bengaluru and Chennai in 2 to 3 days. Other cities can take up to 7 days. Delivery is free for orders above 499 rupees.

You can pay using UPI, credit card, debit card or net banking. Cash on delivery is available for orders below 5000 rupees. We never ask for your OTP or card PIN on a phone call.

If an item arrives damaged, you can ask for a refund. The request must be made within 7 days of delivery. Upload two clear photos of the damaged item. The money is returned to your bank account in 5 working days.

If clothes or shoes are the wrong size, you can exchange them within 10 days. The item must be unused and the price tag must still be attached. Exchange pickup is free for the first time.

Phones and laptops have a warranty of 1 year from the brand. The warranty does not cover water damage or a broken screen. Keep the invoice because the service centre will ask for it.

Gold members pay 999 rupees per year. They get free delivery on every order and early access to sales. Membership can be cancelled within 15 days if no benefit was used.

Our support team is available from 9 AM to 9 PM, Monday to Saturday. For urgent problems, use the chat option in the app. Complaints are normally answered within 48 hours.
"""

# (question, words that must be inside the chunk we find)
TESTS = [
    (
        "How many days do I have to request a refund for a damaged item?",
        "within 7 days of delivery",
    ),
    ("When will the refund money reach my bank?", "5 working days"),
    (
        "My shoes are the wrong size, how long do I have to exchange them?",
        "within 10 days",
    ),
    (
        "Does the warranty cover a broken screen?",
        "does not cover water damage or a broken screen",
    ),
    ("How much does Gold membership cost?", "999 rupees per year"),
    ("What time is customer support open?", "9 AM to 9 PM"),
]


def embed(texts):
    return model.encode(texts, normalize_embeddings=True)


def count_tokens(text):
    return len(model.tokenizer.encode(text, truncation=False))


# ---------- 3 ways to cut ----------
def whole_doc(text):
    return [text]  # no cutting


def fixed_chunks(text, size, overlap):
    chunks = []
    start = 0
    while start < len(text):
        chunks.append(text[start : start + size])
        start = start + size - overlap  # overlap = step back a little
    return chunks


def paragraph_chunks(text, max_size):
    chunks = []
    current = ""
    for paragraph in text.split("\n\n"):
        if current == "":
            current = paragraph
        elif len(current) + len(paragraph) <= max_size:
            current = current + "\n\n" + paragraph  # still fits, so join
        else:
            chunks.append(current)
            current = paragraph
    chunks.append(current)
    return chunks


# ---------- A: can the model read the whole document? ----------
def exp_a():
    print("Characters in document:", len(DOC))
    print()
    print("Tokens in document:", count_tokens(DOC))
    print()
    print("Model reads only first:", model.max_seq_length, "tokens")
    print()

    changed = DOC.replace("9 AM to 9 PM", "1 AM to 2 AM")  # change the LAST paragraph
    vecs = embed([DOC, changed])
    print("Same vector after changing the end?", np.allclose(vecs[0], vecs[1]))


# ---------- B: look at the chunks ----------
def exp_b():
    print("FIXED 200, no overlap")
    for chunk in fixed_chunks(DOC, 200, 0)[:4]:
        print("[", chunk, "]")
        print()

    print("FIXED 200, overlap 50")
    for chunk in fixed_chunks(DOC, 200, 50)[:4]:
        print("[", chunk, "]")
        print()

    print("PARAGRAPH")
    for chunk in paragraph_chunks(DOC, 300)[:4]:
        print("[", chunk, "]")
        print()


# ---------- C: which cutting style finds the answers? ----------
def score_method(name, chunks, show):
    chunk_vecs = embed(chunks)  # embed all chunks ONCE
    correct = 0
    total_characters = 0
    for question, answer in TESTS:
        question_vec = embed([question])[0]
        scores = chunk_vecs @ question_vec  # similarity with every chunk
        best = int(np.argmax(scores))  # position of the highest score
        found = answer in chunks[best]
        total_characters = total_characters + len(chunks[best])
        if found:
            correct += 1
        if show:
            print(
                "   ", found, "| score:", round(float(scores[best]), 3), "|", question
            )
    average = round(total_characters / len(TESTS))
    print(
        name,
        "| chunks:",
        len(chunks),
        "| correct:",
        correct,
        "out of",
        len(TESTS),
        "| characters sent to LLM:",
        average,
    )


def exp_c():
    score_method("FIXED 200, no overlap", fixed_chunks(DOC, 200, 0), True)
    print()
    score_method("FIXED 200, overlap 50", fixed_chunks(DOC, 200, 50), True)
    print()
    score_method("PARAGRAPH", paragraph_chunks(DOC, 300), True)


# ---------- D: too small, too big ----------
def exp_d():
    for size in [40, 100, 200, 400, 800]:
        score_method("FIXED " + str(size), fixed_chunks(DOC, size, 0), False)
    score_method("WHOLE DOC", whole_doc(DOC), False)


# ---------- E: break it ----------
def show_best(question, chunks):
    chunk_vecs = embed(chunks)
    question_vec = embed([question])[0]
    scores = chunk_vecs @ question_vec
    best = int(np.argmax(scores))
    print("Score:", round(float(scores[best]), 3), "| Best chunk:", chunks[best])


def exp_e():
    print("TEST 1: chunk with missing context")
    question = "How long is the warranty for a laptop?"
    print("Question:", question)
    without_title = [
        "It is valid for 1 year from the purchase date.",
        "It is valid for 15 days from the purchase date.",
    ]
    with_title = [
        "Laptop warranty: It is valid for 1 year from the purchase date.",
        "Gold membership cancellation: It is valid for 15 days from the purchase date.",
    ]
    show_best(question, without_title)
    show_best(question, with_title)
    print()

    print("TEST 2: answer is in two different paragraphs")
    question = "What is the time limit for a refund and for an exchange?"
    print("Question:", question)
    chunks = paragraph_chunks(DOC, 300)
    chunk_vecs = embed(chunks)
    question_vec = embed([question])[0]
    scores = chunk_vecs @ question_vec
    order = np.argsort(scores)[::-1]  # positions, highest score first
    for top_k in [1, 2, 3]:
        text = ""
        for position in order[:top_k]:
            text = text + chunks[position]
        print(
            "top_k:",
            top_k,
            "| refund found:",
            "within 7 days of delivery" in text,
            "| exchange found:",
            "within 10 days" in text,
        )


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "A":
        exp_a()
    elif mode == "B":
        exp_b()
    elif mode == "C":
        exp_c()
    elif mode == "D":
        exp_d()
    elif mode == "E":
        exp_e()
