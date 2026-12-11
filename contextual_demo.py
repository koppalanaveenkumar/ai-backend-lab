import asyncio, os, time
import asyncpg
import numpy as np
from fastembed import TextEmbedding
from groq import Groq, RateLimitError
from dotenv import load_dotenv

load_dotenv()
DB  = os.getenv("DATABASE_URL", "postgresql://app:app@localhost:5432/ailab")
emb = TextEmbedding(cache_dir=os.getenv("MODEL_CACHE", "models"))
llm = Groq()

# The document goes FIRST (the same for every chunk → prompt-cache friendly), the chunk LAST
CONTEXT_PROMPT = """<document>
{doc}
</document>
Here is a chunk from the document above:
<chunk>
{chunk}
</chunk>
Write 1-2 short sentences that situate this chunk within the whole document
(whose document it is, which section, what it is about), to improve search retrieval.
Reply with ONLY those sentences."""

# Questions that use the person's NAME, which most chunks don't contain
QUESTIONS = [
    ("Where did Naveenkumar work in 2022?",                "respo"),
    ("What is Naveen's education?",                        "rayalaseema"),
    ("Which cloud platforms has Naveenkumar Koppala used?", "digitalocean"),
]

def situate(doc, chunk):
    for _ in range(5):
        try:
            r = llm.chat.completions.create(
                model="openai/gpt-oss-20b",
                messages=[{"role": "user", "content": CONTEXT_PROMPT.format(doc=doc, chunk=chunk)}],
                temperature=0, reasoning_effort="low", max_tokens=400)
            return (r.choices[0].message.content or "").strip()
        except RateLimitError:                 # free tier: 8000 tokens/min
            print("   rate limited, waiting 20 s...")
            time.sleep(20)
    return ""

def rank_of(question, texts, target):
    q = next(emb.embed([question]))
    vecs = list(emb.embed(texts))
    sims = [float(np.dot(q, v) / (np.linalg.norm(q) * np.linalg.norm(v))) for v in vecs]
    order = sorted(range(len(texts)), key=lambda i: sims[i], reverse=True)
    return order.index(target) + 1, sims[target]

async def main():
    conn = await asyncpg.connect(DB)
    doc_id = await conn.fetchval("""
        SELECT id FROM documents
        WHERE filename ILIKE '%naveenkumar%' AND status = 'ready'
        ORDER BY created_at DESC LIMIT 1""")
    rows = await conn.fetch(
        "SELECT content FROM doc_chunks WHERE document_id = $1 ORDER BY chunk_index", doc_id)
    await conn.close()

    plain = [r["content"] for r in rows]
    whole_doc = "\n\n".join(plain)
    print(f"{len(plain)} chunks. Writing a context for each (this takes ~1-2 min on the free tier)...")

    contextual = []
    for i, chunk in enumerate(plain):
        ctx = situate(whole_doc, chunk)
        contextual.append(ctx + "\n\n" + chunk)
        print(f"  [{i}] {ctx[:110]}")

    print()
    for question, keyword in QUESTIONS:
        target = next(i for i, c in enumerate(plain) if keyword in c.lower())   # the right chunk
        r1, s1 = rank_of(question, plain, target)
        r2, s2 = rank_of(question, contextual, target)
        print(f"Q: {question}")
        print(f"   plain chunks     : rank {r1:2}  sim {s1:.3f}")
        print(f"   contextual chunks: rank {r2:2}  sim {s2:.3f}\n")

asyncio.run(main())