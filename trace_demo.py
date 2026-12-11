import asyncio, os, time
import asyncpg
from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder
from groq import Groq
from langfuse import get_client, propagate_attributes
from dotenv import load_dotenv

load_dotenv()

langfuse = get_client()


DB = os.getenv("DATABASE_URL", "postgresql://app:app@localhost:5432/ailab")
CACHE = os.getenv("MODEL_CACHE", "models")
emb = TextEmbedding(cache_dir=CACHE)
rr = TextCrossEncoder(model_name="Xenova/ms-marco-MiniLM-L-6-v2", cache_dir=CACHE)
llm = Groq()
MODEL = "openai/gpt-oss-20b"

# ⚠️ Check current prices on Groq's pricing page and update these (USD per 1M tokens)
PRICE_IN, PRICE_OUT = 0.17, 0.36  # Groq gpt-oss-20b, USD per 1M tokens
USD_TO_INR = 92.60


def to_pg(vec):
    return "[" + ",".join(str(x) for x in vec) + "]"


async def answer(question: str, user_email: str):
    # The ROOT span = the whole trace for this request
    with langfuse.start_as_current_observation(
        as_type="span", name="rag-question"
    ) as root:
        with propagate_attributes(user_id=user_email, trace_name="rag-question"):
            root.update(input={"question": question})

            # Step 1: embed
            with langfuse.start_as_current_observation(as_type="span", name="embed"):
                q_vec = next(emb.embed([question]))

            # Step 2: vector search
            with langfuse.start_as_current_observation(
                as_type="span", name="search"
            ) as span:
                conn = await asyncpg.connect(DB)
                rows = await conn.fetch(
                    """
                    SELECT content, 1 - (embedding <=> $1::vector) AS sim
                    FROM doc_chunks ORDER BY embedding <=> $1::vector LIMIT 20""",
                    to_pg(q_vec),
                )
                await conn.close()
                unique, seen = [], set()
                for r in rows:
                    if r["content"] not in seen:
                        seen.add(r["content"])
                        unique.append(r)
                span.update(
                    output={
                        "candidates": len(rows),
                        "after_dedupe": len(unique),
                        "best_similarity": round(rows[0]["sim"], 3),
                    }
                )
                rows = unique[:10]

            # Step 3: rerank → top 4
            with langfuse.start_as_current_observation(
                as_type="span", name="rerank"
            ) as span:
                scores = list(rr.rerank(question, [r["content"] for r in rows]))
                top = sorted(zip(scores, rows), key=lambda x: x[0], reverse=True)[:4]
                span.update(
                    output={"top_rerank_scores": [round(float(s), 2) for s, _ in top]}
                )

            # Step 4: the LLM call = a GENERATION (model, prompt, answer, tokens)
            context = "\n\n".join(r["content"] for _, r in top)
            prompt = f"Answer briefly from these documents only:\n{context}\n\nQuestion: {question}"
            with langfuse.start_as_current_observation(
                as_type="generation", name="llm-answer", model=MODEL
            ) as gen:
                r = llm.chat.completions.create(
                    model=MODEL,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0,
                    reasoning_effort="low",
                    max_tokens=1000,
                )
                text = r.choices[0].message.content or ""
                u = r.usage
                cost_inr = (
                    (u.prompt_tokens * PRICE_IN + u.completion_tokens * PRICE_OUT)
                    / 1e6
                    * USD_TO_INR
                )
                gen.update(
                    input=prompt,
                    output=text,
                    usage_details={
                        "input_tokens": u.prompt_tokens,
                        "output_tokens": u.completion_tokens,
                    },
                    metadata={"cost_inr": round(cost_inr, 5)},
                )

            root.update(output={"answer": text})
            return text, u.prompt_tokens, u.completion_tokens, cost_inr


async def main():
    questions = [
        "What is his education?",
        "Has he worked with DigitalOcean?",
        "Summarize his professional background.",
    ]
    total = 0.0
    for q in questions:
        t = time.perf_counter()
        text, tin, tout, cost = await answer(q, "naveen@example.com")
        total += cost
        print(f"{q}\n   → {text[:80]!r}")
        print(
            f"   {int((time.perf_counter() - t) * 1000)} ms | in={tin} out={tout} | ₹{cost:.5f}\n"
        )
    print(f"Total for {len(questions)} questions: ₹{total:.5f}")
    langfuse.flush()  # send everything to Langfuse before the script exits


asyncio.run(main())
