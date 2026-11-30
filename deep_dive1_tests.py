import numpy as np
from fastembed import TextEmbedding

model = TextEmbedding()


def cosine(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def compare(text1: str, text2: str, label: str):
    v1, v2 = list(model.embed([text1, text2]))
    score = cosine(v1, v2)
    print(f"\n[{label}]  score = {score:.2f}")
    print(f"   A: {text1[:60]}")
    print(f"   B: {text2[:60]}{'...' if len(text2) > 60 else ''}")


# Test 1: word order
compare("dog bites man", "man bites dog", "Word order")

# Test 2: negation
compare("I want a refund", "I don't want a refund", "Negation")

# Test 3: numbers
compare("Refund in 5 days", "Refund in 50 days", "Numbers")

# Test 4: truncation (512-token limit)
base = "Refunds are processed within 5-7 working days."
junk = " The weather is sunny and cricket is popular." * 200
compare(base, base + junk, "Truncation: base vs base + long junk at END")

# Test 5: same junk added at the START instead (for comparison)
compare(base, junk + " " + base, "Truncation: base vs long junk + base at END")
