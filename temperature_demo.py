from collections import Counter
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
client = Groq()
PROMPT = [
    {
        "role": "user",
        "content": "Invent a name for a new coffee shop. Reply with the name only.",
    }
]

MODEL = "allam-2-7b"  # a model that does NOT think first


def sample(n=6, **settings):
    answers = []
    for _ in range(n):
        r = client.chat.completions.create(
            model=MODEL,
            messages=PROMPT,
            max_tokens=50,
            # reasoning_effort="low",
            **settings,
        )
        answers.append((r.choices[0].message.content or "").strip().strip(".").lower())
    return Counter(answers)


for label, settings in [
    ("T=0", {"temperature": 0}),
    ("T=0.7", {"temperature": 0.7}),
    ("T=1.5", {"temperature": 1.5}),
    ("T=1.5 + top_p=0.1", {"temperature": 1.5, "top_p": 0.1}),
]:
    print(f"{label:20}", dict(sample(**settings)))
