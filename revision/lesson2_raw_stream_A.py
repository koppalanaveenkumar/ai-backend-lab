import os, time, httpx, json
from dotenv import load_dotenv

load_dotenv()

start = time.perf_counter()
with httpx.stream(
    "POST",
    "https://api.groq.com/openai/v1/chat/completions",
    headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"},
    json={
        "model": "openai/gpt-oss-20b",
        "messages": [
            {"role": "user", "content": "Count from 1 to 5, one number per line."}
        ],
        "stream": True,
        "max_tokens": 500,
        "reasoning_effort": "low",
    },
    timeout=60,
) as r:
    for line in r.iter_lines():
        if line.startswith("data: ") and line != "data: [DONE]":
            ms = (time.perf_counter() - start) * 1000
            delta = json.loads(line[6:])["choices"][0]["delta"]
            print(f"{ms:6.0f} ms | {delta}")
