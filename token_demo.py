import tiktoken

enc = tiktoken.get_encoding("o200k_base")

samples = [
    "Hello, how are you?",
    "నమస్కారం, మీరు ఎలా ఉన్నారు?",
    "def add(a, b): return a + b",
    "Rayalaseema University",
    "1234567890",
    "unbelievably",
]

for text in samples:
    ids = enc.encode(text)
    pieces = [enc.decode([i]) for i in ids]
    print(f"{len(text):3} chars → {len(ids):3} tokens  {pieces}")