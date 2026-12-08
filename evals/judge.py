import json
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
client = Groq()
JUDGE_MODEL = "openai/gpt-oss-20b"

CORRECTNESS_PROMPT = """You are a strict grader. Compare the ANSWER to the REFERENCE.
PASS if the answer contains every key fact of the reference. Wording may differ.
Do NOT judge extra details here; only check that the reference facts are present.
FAIL if a key fact is missing or wrong, or the answer refuses.
Reply ONLY with JSON: {"verdict": "PASS" or "FAIL", "reason": "<one short sentence>"}"""

FAITHFULNESS_PROMPT = """You check an ANSWER against the DOCUMENTS it was based on.
PASS if every factual claim in the answer is supported by the documents.
FAIL if any claim (a degree, employer, date, number or skill) is not in the documents.
Reply ONLY with JSON: {"verdict": "PASS" or "FAIL", "reason": "<one short sentence>"}"""


def _grade(system: str, user: str):
    r = client.chat.completions.create(
        model=JUDGE_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        response_format={"type": "json_object"},
        temperature=0,
        reasoning_effort="low",
        max_tokens=1000,
    )
    result = json.loads(r.choices[0].message.content)
    return result["verdict"] == "PASS", result["reason"]


def judge(question: str, answer: str, reference: str):
    """Correctness: are the reference's key facts in the answer?"""
    return _grade(
        CORRECTNESS_PROMPT,
        f"<question>{question}</question>\n"
        f"<reference>{reference}</reference>\n"
        f"<answer>{answer}</answer>",
    )


def judge_faithful(answer: str, documents: str):
    """Faithfulness: is every claim in the answer supported by the documents?"""
    return _grade(
        FAITHFULNESS_PROMPT,
        f"<documents>{documents}</documents>\n" f"<answer>{answer}</answer>",
    )
