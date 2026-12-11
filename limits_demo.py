import hashlib, json, os, time
import numpy as np
import redis
from fastembed import TextEmbedding
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
r = redis.Redis(host="localhost", port=6379, decode_responses=True)
llm = Groq()
MODEL = "openai/gpt-oss-20b"


# ---------- 1. Rate limiting: fixed window, per user ----------
def allow_request(user, limit=5, window=60):
    key = f"rl:{user}:{int(time.time() // window)}"  # one counter per user per minute
    count = r.incr(key)  # atomic +1
    if count == 1:
        r.expire(key, window)  # Redis deletes it after the window
    return count <= limit, count


print("=== 1. Rate limiting (5 requests/minute per user) ===")
for i in range(1, 9):
    ok, n = allow_request("naveen")
    print(
        f"  request {i}: {'✅ allowed' if ok else '⛔ 429 Too Many Requests'}  (count={n})"
    )

# ---------- 2. Exact-match answer cache ----------
DOC_VERSION = "v1"  # bump this when the user's documents change


def cache_key(user, question):
    normalised = " ".join(question.lower().split())  # lowercase + collapse spaces
    raw = f"{user}|{DOC_VERSION}|{MODEL}|{normalised}"
    return "ans:" + hashlib.sha256(raw.encode()).hexdigest()


def ask_llm(question):
    resp = llm.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": question}],
        temperature=0,
        reasoning_effort="low",
        max_tokens=1000,
    )
    return resp.choices[0].message.content, resp.usage.total_tokens


def cached_ask(user, question, ttl=3600):
    key = cache_key(user, question)
    t = time.perf_counter()
    hit = r.get(key)
    if hit:
        return (
            json.loads(hit)["answer"],
            0,
            int((time.perf_counter() - t) * 1000),
            "HIT ",
        )
    answer, tokens = ask_llm(question)
    r.setex(key, ttl, json.dumps({"answer": answer}))  # store with expiry
    return answer, tokens, int((time.perf_counter() - t) * 1000), "MISS"


print("\n=== 2. Exact-match cache ===")
for user, q in [
    ("naveen", "In one sentence, what is Docker?"),
    ("naveen", "In one sentence, what is Docker?"),
    ("naveen", "  in one sentence,   WHAT is docker? "),
    ("hima", "In one sentence, what is Docker?"),
]:
    answer, tokens, ms, status = cached_ask(user, q)
    print(f"  {status} {user:7} {ms:5} ms  {tokens:4} tokens  ← {q!r}")

# ---------- 3. Why semantic caching is risky ----------
print("\n=== 3. Semantic cache danger ===")
emb = TextEmbedding(cache_dir=os.getenv("MODEL_CACHE", "models"))
base = "What is his education?"
for other in [
    "Tell me about his education.",
    "What is her education?",
    "What is his salary?",
]:
    a, b = list(emb.embed([base, other]))
    sim = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
    print(f"  {sim:.3f}  {base!r}  vs  {other!r}")


# ---------- 4. Daily token budget per user ----------
def tokens_used_today(user):
    return int(r.get(f"budget:{user}:{time.strftime('%Y-%m-%d')}") or 0)


def charge(user, tokens):
    key = f"budget:{user}:{time.strftime('%Y-%m-%d')}"
    r.incrby(key, tokens)
    r.expire(key, 86400)


print("\n=== 4. Daily budget (500 tokens per user) ===")
LIMIT = 500
for q in [
    "What is Kubernetes?",
    "What is Redis?",
    "What is SQS?",
    "What is Terraform?",
]:
    used = tokens_used_today("tester")
    if used >= LIMIT:
        print(f"  ⛔ budget exhausted ({used}/{LIMIT}) → blocked: {q!r}")
        continue
    _, tokens = ask_llm(f"In one sentence: {q}")
    charge("tester", tokens)
    print(
        f"  ✅ {q!r} used {tokens} tokens → total {tokens_used_today('tester')}/{LIMIT}"
    )
