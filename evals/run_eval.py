import json, os, re, sys, time, statistics
import httpx
from judge import judge, judge_faithful

API = os.getenv("API_URL", "http://localhost:8000")
CITE = re.compile(r"\[(\d+)\]")


def is_refusal(answer: str) -> bool:
    return "couldn't find" in answer.lower()


def login(client, email):
    r = client.post(f"{API}/login", json={"email": email})
    r.raise_for_status()
    return r.json()["access_token"]


def grade(case, data, ms):
    answer, sources = data["answer"], data["sources"]
    refused = is_refusal(answer)
    g = {
        "id": case["id"],
        "question": case["question"],
        "ms": ms,
        "tokens": data["input_tokens"] + data["output_tokens"],
    }

    # NEW: open answer → LLM judge
    if "reference" in case:
        docs = "\n\n".join(s["content"] for s in sources)
        ok_correct, why_correct = judge(case["question"], answer, case["reference"])
        ok_faithful, why_faithful = judge_faithful(answer, docs)
        ok = ok_correct and ok_faithful
        g["kind"] = "judge"
        g["reason"] = (
            f"correct={ok_correct} ({why_correct}) | faithful={ok_faithful} ({why_faithful})"
        )
        g["verdict"] = "PASS" if ok else ("FALSE_REFUSAL" if refused else "FAIL")
        return g

    if case["should_answer"]:
        kw = case["expect"].lower()
        g["kind"] = "keyword"
        g["retrieved"] = any(kw in s["content"].lower() for s in sources)
        g["correct"] = (not refused) and kw in answer.lower()
        cited = [int(n) for n in CITE.findall(answer)]
        g["cited_ok"] = bool(cited) and all(1 <= n <= len(sources) for n in cited)
        if refused:
            g["verdict"] = "FALSE_REFUSAL"
        elif g["correct"] and g["cited_ok"]:
            g["verdict"] = "PASS"
        else:
            g["verdict"] = "FAIL"
    else:
        g["kind"] = "refuse"
        g["verdict"] = "PASS" if refused else "HALLUCINATION"
    return g


def report(rs):
    for g in rs:
        icon = "✅" if g["verdict"] == "PASS" else "❌"
        extra = (
            f"  retrieved={g['retrieved']} cited={g['cited_ok']}"
            if "retrieved" in g
            else ""
        )
        print(
            f"{icon} {g['id']:<15} {g['verdict']:<14} {g['ms']:>5} ms{extra} {g.get('reason', '')}"
        )

    answerable = [g for g in rs if "retrieved" in g]
    unanswerable = [g for g in rs if g["kind"] == "refuse"]
    judged = [g for g in rs if g["kind"] == "judge"]
    lat = sorted(g["ms"] for g in rs)
    p95 = lat[min(len(lat) - 1, int(len(lat) * 0.95))]

    print("\n========== SUMMARY ==========")
    print(f"Pass rate          : {sum(g['verdict'] == 'PASS' for g in rs)}/{len(rs)}")
    print(
        f"Retrieval hit rate : {sum(g['retrieved'] for g in answerable)}/{len(answerable)}"
    )
    print(
        f"Answer correct     : {sum(g['correct'] for g in answerable)}/{len(answerable)}"
    )
    print(
        f"Correct refusals   : {sum(g['verdict'] == 'PASS' for g in unanswerable)}/{len(unanswerable)}"
    )
    print(
        f"Judge passed       : {sum(g['verdict'] == 'PASS' for g in judged)}/{len(judged)}"
    )
    print(f"Latency p50 / p95  : {lat[len(lat) // 2]} / {p95} ms")
    print(f"Avg tokens         : {statistics.mean(g['tokens'] for g in rs):.0f}")


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else "run"
    with open("evals/cases.json", encoding="utf-8") as f:
        cases = json.load(f)
    results, tokens = [], {}

    with httpx.Client(timeout=60) as client:
        for case in cases:
            user = case.get("user", "naveen@example.com")
            if user not in tokens:
                tokens[user] = login(client, user)
            t = time.perf_counter()
            r = client.post(
                f"{API}/ask",
                json={"question": case["question"]},
                headers={"Authorization": f"Bearer {tokens[user]}"},
            )
            r.raise_for_status()
            results.append(grade(case, r.json(), int((time.perf_counter() - t) * 1000)))

    report(results)
    os.makedirs("evals/results", exist_ok=True)
    with open(f"evals/results/{label}.json", "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved → evals/results/{label}.json")

    if any(g["verdict"] != "PASS" for g in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
