# uvicorn revision.stream_api:app --port 8002
# curl -N "http://localhost:8002/stream?q=Explain%20Docker%20in%2050%20words"

import time
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client = Groq()
MODEL = "openai/gpt-oss-20b"
MESSAGES = [{"role": "user", "content": "Explain Docker in about 150 words."}]

# 1. Without streaming: the user sees NOTHING until the end
t = time.perf_counter()
r = client.chat.completions.create(
    model=MODEL, messages=MESSAGES, max_tokens=1500, reasoning_effort="low"
)
print(
    f"WITHOUT streaming: blank screen for {(time.perf_counter() - t) * 1000:.0f} ms, then everything\n"
)

# 2. With streaming: print each piece as it arrives
t = time.perf_counter()
first = None
full = ""
stream = client.chat.completions.create(
    model=MODEL, messages=MESSAGES, max_tokens=1500, reasoning_effort="low", stream=True
)

for chunk in stream:
    piece = chunk.choices[0].delta.content if chunk.choices else None
    if piece:
        if first is None:
            first = (time.perf_counter() - t) * 1000
        print(piece, end="", flush=True)  # flush = show it NOW, don't wait
        full += piece  # join the pieces into the full answer

total = (time.perf_counter() - t) * 1000

print(
    f"\n\nWITH streaming: first words after {first:.0f} ms, finished after {total:.0f} ms"
)
print(f"Full answer length: {len(full)} characters")
