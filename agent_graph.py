import asyncio, json, operator, os
from datetime import date
from typing import Annotated, TypedDict
import asyncpg
from fastembed import TextEmbedding
from groq import AsyncGroq
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from dotenv import load_dotenv

load_dotenv()
DB = os.getenv("DATABASE_URL", "postgresql://app:app@localhost:5432/ailab")
emb = TextEmbedding(cache_dir=os.getenv("MODEL_CACHE", "models"))
llm = AsyncGroq()
MODEL = "openai/gpt-oss-20b"
conn = None  # set in main()

# ---------- Tools (same as Lesson 24 + one RISKY tool) ----------
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_documents",
            "description": "Search the user's uploaded documents (such as resumes) and return relevant passages. "
            "You may call it several times with different queries.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "months_between",
            "description": "Count months between two MM/YYYY dates ('present' allowed). Use instead of doing maths.",
            "parameters": {
                "type": "object",
                "properties": {"start": {"type": "string"}, "end": {"type": "string"}},
                "required": ["start", "end"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "send_email",
            "description": "Send an email to a candidate. This is a REAL action and requires human approval.",
            "parameters": {
                "type": "object",
                "properties": {
                    "to": {"type": "string"},
                    "subject": {"type": "string"},
                    "body": {"type": "string"},
                },
                "required": ["to", "subject", "body"],
            },
        },
    },
]

SYSTEM = """You are a recruiting assistant working with the user's documents.
Use search_documents to find facts, months_between for date maths, and send_email only when asked to email someone.
Answer only from tool results. If several items match, list all of them. Keep answers short."""


async def search_documents(query):
    vec = "[" + ",".join(str(x) for x in next(emb.embed([query]))) + "]"
    rows = await conn.fetch(
        """
        SELECT c.content FROM doc_chunks c JOIN documents d ON d.id = c.document_id
        WHERE d.status = 'ready' ORDER BY c.embedding <=> $1::vector LIMIT 10""",
        vec,
    )
    unique = list(dict.fromkeys(r["content"] for r in rows))[:3]  # dedupe, keep order
    return "\n\n".join(f"[{i}] {c[:800]}" for i, c in enumerate(unique, 1))


def months_between(start, end):
    def parse(s):
        if s.strip().lower() == "present":
            return date.today().year, date.today().month
        m, y = s.split("/")
        return int(y), int(m)

    (y1, m1), (y2, m2) = parse(start), parse(end)
    return str((y2 - y1) * 12 + (m2 - m1))


def send_email(to, subject, body):
    print(f"\n   📧 EMAIL SENT to {to} | {subject}\n      {body[:120]}")
    return f"Email sent to {to}."


# ---------- State: what travels between nodes ----------
class State(TypedDict):
    messages: Annotated[
        list, operator.add
    ]  # operator.add = APPEND new messages, don't replace
    approved: bool  # set by the approval node


# ---------- Nodes ----------
async def agent_node(state: State):
    resp = await llm.chat.completions.create(
        model=MODEL,
        messages=state["messages"],
        tools=TOOLS,
        tool_choice="auto",
        temperature=0,
        reasoning_effort="low",
        max_tokens=2000,
    )
    msg = resp.choices[0].message
    out = {"role": "assistant", "content": msg.content or ""}
    if msg.tool_calls:
        out["tool_calls"] = [tc.model_dump() for tc in msg.tool_calls]
        for tc in msg.tool_calls:
            print(f"   🤖 agent wants: {tc.function.name}({tc.function.arguments})")
    return {"messages": [out]}


async def approval_node(state: State):
    calls = [
        tc
        for tc in state["messages"][-1]["tool_calls"]
        if tc["function"]["name"] == "send_email"
    ]
    # ⏸️ The graph PAUSES here. Everything so far is saved by the checkpointer.
    decision = interrupt(
        {
            "action": "send_email",
            "emails": [json.loads(tc["function"]["arguments"]) for tc in calls],
        }
    )
    return {"approved": decision == "yes"}


async def tools_node(state: State):
    results = []
    for tc in state["messages"][-1]["tool_calls"]:
        name, args = tc["function"]["name"], json.loads(
            tc["function"]["arguments"] or "{}"
        )
        if name == "search_documents":
            result = await search_documents(args["query"])
        elif name == "months_between":
            result = months_between(**args)
        elif name == "send_email":
            result = (
                send_email(**args)
                if state.get("approved")
                else "The human REJECTED this email, so it was NOT sent. Tell the user it wasn't sent and ask if they want changes."
            )
        else:
            result = f"Unknown tool {name}"
        results.append({"role": "tool", "tool_call_id": tc["id"], "content": result})
    return {"messages": results, "approved": False}  # reset approval after use


# ---------- Conditional edge: where to go after the agent ----------
def route_after_agent(state: State):
    last = state["messages"][-1]
    if not last.get("tool_calls"):
        return END
    names = [tc["function"]["name"] for tc in last["tool_calls"]]
    return "approval" if "send_email" in names else "tools"


# ---------- Build the graph ----------
builder = StateGraph(State)
builder.add_node("agent", agent_node)
builder.add_node("approval", approval_node)
builder.add_node("tools", tools_node)
builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", route_after_agent)
builder.add_edge("approval", "tools")
builder.add_edge("tools", "agent")  # ← this edge makes the LOOP
graph = builder.compile(checkpointer=InMemorySaver())  # saves state after every step


async def ask(question, thread_id):
    print(f"\nQ: {question}")
    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": 15,
    }  # = max steps
    result = await graph.ainvoke(
        {
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": question},
            ],
            "approved": False,
        },
        config,
    )
    while "__interrupt__" in result:  # paused for a human
        payload = result["__interrupt__"][0].value
        print(
            f"\n   ⏸️  PAUSED, approval needed: {json.dumps(payload, indent=2)[:400]}"
        )
        decision = input("   Approve sending? (yes/no): ").strip().lower()
        result = await graph.ainvoke(
            Command(resume=decision), config
        )  # resume the SAME thread
    print(f"   ✅ {result['messages'][-1]['content']}")


async def main():
    global conn
    conn = await asyncpg.connect(DB)
    await ask(
        "How many months did he work at Anukta Infotech, and which cloud platforms did he use there?",
        "t1",
    )
    await ask(
        "Find the candidate's email in his resume and send him an interview invitation for Monday 10 AM.",
        "t2",
    )
    await conn.close()


asyncio.run(main())
