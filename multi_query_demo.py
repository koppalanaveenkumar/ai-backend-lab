import asyncio, json, os
import asyncpg
from fastembed import TextEmbedding
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
DB = os.getenv("DATABASE_URL", "postgresql://app:app@localhost:5432/ailab")
emb = TextEmbedding(cache_dir=os.getenv("MODEL_CACHE", "models"))
llm = Groq()


# (vague question, a keyword that must be in the right chunk)
CASES = [
    ("college?", "rayalaseema"),
    ("where did he study", "rayalaseema"),
    ("cloud stuff he used", "digitalocean"),
    ("what did he do in 2022", "respo"),
]

REWRITE_PROMPT = """You turn a user's question into 3 search queries for searching a resume.
Make each query clear and complete, using words a resume would contain
(for example: education, university, degree, experience, company, skills, cloud).
Keep the original meaning.
Reply ONLY with JSON: {"queries": ["...", "...", "..."]}"""


def expand(question):
    r = llm.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {"role": "system", "content": REWRITE_PROMPT},
            {"role": "user", "content": question},
        ],
        response_format={"type": "json_object"},
        temperature=0,
        reasoning_effort="low",
        max_tokens=600,
    )
    return json.loads(r.choices[0].message.content)["queries"]


def to_pg(vec):
    return "[" + ",".join(str(x) for x in vec) + "]"


async def search(conn, vec, k=5):
    return await conn.fetch(
        """
        SELECT content, 1 - (embedding <=> $1::vector) AS sim
        FROM doc_chunks ORDER BY embedding <=> $1::vector LIMIT $2""",
        to_pg(vec),
        k,
    )


def rank_of(rows, keyword):
    for i, r in enumerate(rows, start=1):
        if keyword in r["content"].lower():
            return i
    return None  # not in the top 5


async def main():
    conn = await asyncpg.connect(DB)
    for question, keyword in CASES:
        # 1. single query (what we do today)
        single = await search(conn, next(emb.embed([question])))

        # 2. multi-query: original + 3 rewrites, merged
        queries = [question] + expand(question)
        merged = {}
        for vec in emb.embed(queries):
            for r in await search(conn, vec):
                if r["content"] not in merged or r["sim"] > merged[r["content"]]["sim"]:
                    merged[r["content"]] = r  # keep each chunk's best score
        multi = sorted(merged.values(), key=lambda r: r["sim"], reverse=True)[:5]

        print(f"\nQ: {question!r}")
        print(f"   rewrites    : {queries[1:]}")
        print(
            f"   single-query: rank of '{keyword}' = {rank_of(single, keyword)}  (best sim {single[0]['sim']:.3f})"
        )
        print(
            f"   multi-query : rank of '{keyword}' = {rank_of(multi, keyword)}  (best sim {multi[0]['sim']:.3f})"
        )
    await conn.close()


asyncio.run(main())
