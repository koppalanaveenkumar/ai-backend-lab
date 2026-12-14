"""
docker compose up -d redis postgres
pip install redis "psycopg[binary]"
"""

import json, sys, time, uuid
import psycopg
import redis
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
client = Groq()
MODEL = "openai/gpt-oss-20b"
SYSTEM = "You are a friendly assistant. Reply in one or two sentences."

MAX_MESSAGES = 100  # keep only the last 6 messages (3 user + 3 assistant)
TTL_SECONDS = 3600  # forget a conversation 1 hour after its last message
PRICE_IN, PRICE_OUT, USD_TO_INR = 0.17, 0.36, 85


# ---------- Connections ----------
r = redis.Redis(host="localhost", port=6379, decode_responses=True)  # the order pad
db = psycopg.connect(
    "postgresql://app:app@localhost:5432/ailab", autocommit=True
)  # the bill book
db.execute("""
    CREATE TABLE IF NOT EXISTS usage_log (
        id              SERIAL PRIMARY KEY,
        session_id      TEXT,
        model           TEXT,
        input_tokens    INT,
        output_tokens   INT,
        cost_inr        NUMERIC(10, 5),
        latency_ms      INT,
        created_at      TIMESTAMPTZ DEFAULT now()
    )
""")


# ---------- Memory ----------
def load_history(session_id):
    return [
        json.loads(m) for m in r.lrange(f"chat:{session_id}", 0, -1)
    ]  # LRANGE key 0 -1	Read the whole list


def save_turn(session_id, user_msg, reply):
    key = f"chat:{session_id}"
    r.rpush(
        key,
        json.dumps({"role": "user", "content": user_msg}),
        json.dumps({"role": "assistant", "content": reply}),
    )
    r.ltrim(key, -MAX_MESSAGES, -1)  # keep only the newest messages
    # r.expire(key, TTL_SECONDS)  # reset the countdown on every message


# ---------- Cost ----------
def cost_inr(input_tokens, output_tokens):
    return (
        (input_tokens * PRICE_IN + output_tokens * PRICE_OUT) / 1_000_000 * USD_TO_INR
    )


# ---------- One chat turn ----------
def chat(session_id, user_msg):
    history = load_history(session_id)
    messages = (
        [{"role": "system", "content": SYSTEM}]
        + history
        + [{"role": "user", "content": user_msg}]
    )

    t = time.perf_counter()
    resp = client.chat.completions.create(
        model=MODEL, messages=messages, max_tokens=1000, reasoning_effort="low"
    )

    ms = int((time.perf_counter() - t) * 1000)
    reply = resp.choices[0].message.content or ""

    if reply:
        save_turn(session_id, user_msg, reply)

    u = resp.usage
    cost = cost_inr(u.prompt_tokens, u.completion_tokens)
    db.execute(
        """INSERT INTO usage_log (session_id, model, input_tokens, output_tokens, cost_inr, latency_ms)
                  VALUES (%s, %s, %s, %s, %s, %s)""",
        (session_id, MODEL, u.prompt_tokens, u.completion_tokens, cost, ms),
    )

    key = f"chat:{session_id}"
    print(
        f"   [in={u.prompt_tokens} out={u.completion_tokens} ₹{cost:.5f} {ms} ms"
        f" | history: {r.llen(key)} msgs, forgets in {r.ttl(key)} s]"
    )

    return reply


# ---------- Run ----------
if __name__ == "__main__":
    if sys.argv[1] == "demo-trim":
        sid = f"trim-{uuid.uuid4().hex[:6]}"  # a brand-new session each time
        for m in [
            "My name is Naveen.",
            "I live in Hyderabad.",
            "I like biryani.",
            "I work on backend systems.",
            "What is my name?",
        ]:
            print(f"\nYou: {m}")
            print("Bot:", chat(sid, m))
    else:
        session_id, message = sys.argv[1], sys.argv[2]
        print("Bot:", chat(session_id, message))
