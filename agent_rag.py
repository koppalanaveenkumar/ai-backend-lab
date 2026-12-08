import asyncio, json, os
from datetime import date
import asyncpg
from fastembed import TextEmbedding
from groq import AsyncGroq
from dotenv import load_dotenv

load_dotenv()
DB = os.getenv("DATABASE_URL", "postgresql://app:app@localhost:5432/ailab")
emb = TextEmbedding(cache_dir=os.getenv("MODEL_CACHE", "models"))
llm = AsyncGroq()
MODEL = "openai/gpt-oss-20b"
MAX_STEPS = 6

# ---------- Tools: name + description + JSON schema (the model sees ONLY this) ----------
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_documents",
            "description": "Search the user's uploaded documents (such as resumes) and return the most "
            "relevant passages. Use it for any question about the documents. Write a clear, "
            "specific query. You may call it several times with different queries.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "A clear search query"}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "months_between",
            "description": "Count the months between two dates in MM/YYYY format. "
            "Use 'present' for the current month. Use this instead of doing date maths yourself.",
            "parameters": {
                "type": "object",
                "properties": {"start": {"type": "string"}, "end": {"type": "string"}},
                "required": ["start", "end"],
            },
        },
    },
]

SYSTEM = """You are a research assistant for the user's documents.
- Use search_documents to find facts. Search again with a different query if the results are not enough.
- Use months_between for date arithmetic.
- If the question does not need the documents (for example a greeting), answer directly without tools.
- Answer ONLY from what the tools returned. If you cannot find it, say so.
- Keep the final answer short."""


# ---------- Tool implementations (YOUR code: the model never touches the DB directly) ----------
async def search_documents(conn, query: str) -> str:
    vec = "[" + ",".join(str(x) for x in next(emb.embed([query]))) + "]"
    rows = await conn.fetch(
        """
        SELECT c.content, 1 - (c.embedding <=> $1::vector) AS sim
        FROM doc_chunks c JOIN documents d ON d.id = c.document_id
        WHERE d.status = 'ready'
        ORDER BY c.embedding <=> $1::vector LIMIT 10""",
        vec,
    )
    unique, seen = [], set()
    for r in rows:  # dedupe (Lesson 21's lesson!)
        if r["content"] not in seen:
            seen.add(r["content"])
            unique.append(r)
    return "\n\n".join(
        f"[{i}] {r['content'][:600]}" for i, r in enumerate(unique[:3], 1)
    )


def months_between(start: str, end: str) -> str:
    def parse(s):
        if s.strip().lower() == "present":
            t = date.today()
            return t.year, t.month
        m, y = s.split("/")
        return int(y), int(m)

    (y1, m1), (y2, m2) = parse(start), parse(end)
    return str((y2 - y1) * 12 + (m2 - m1))


# ---------- The agent loop ----------
async def run_agent(conn, question: str):
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]
    total_tokens = 0

    for step in range(1, MAX_STEPS + 1):
        resp = await llm.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0,
            reasoning_effort="low",
            max_tokens=2000,
        )
        total_tokens += resp.usage.total_tokens
        msg = resp.choices[0].message

        if not msg.tool_calls:  # no tool requested → final answer
            return msg.content, step, total_tokens

        # remember what the model asked for
        messages.append(
            {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [tc.model_dump() for tc in msg.tool_calls],
            }
        )

        # run each requested tool and give back the result
        for tc in msg.tool_calls:
            args = json.loads(tc.function.arguments or "{}")
            print(f"   step {step}: 🔧 {tc.function.name}({args})")
            if tc.function.name == "search_documents":
                result = await search_documents(conn, args["query"])
            elif tc.function.name == "months_between":
                result = months_between(**args)
            else:
                result = f"Unknown tool: {tc.function.name}"
            print(f"            ↳ {result[:90]!r}")
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})

    return "Stopped: reached the maximum number of steps.", MAX_STEPS, total_tokens


async def main():
    conn = await asyncpg.connect(DB)
    for q in [
        "Hi! What can you help me with?",
        "What is his education?",
        "How many months did he work at Anukta Infotech, and which cloud platform did he use there?",
        "Compare the company he worked at in 2022 with his current company.",
    ]:
        print(f"\nQ: {q}")
        answer, steps, tokens = await run_agent(conn, q)
        print(f"   ✅ {answer}")
        print(f"   [{steps} LLM calls, {tokens} tokens]")
    await conn.close()


asyncio.run(main())
