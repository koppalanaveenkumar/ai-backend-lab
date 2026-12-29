import psycopg
from dotenv import load_dotenv
from groq import Groq
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer
from typing import Any

load_dotenv()

llm = Groq()
model = SentenceTransformer("all-MiniLM-L6-v2")
conn = psycopg.connect(
    "postgresql://revision:revision@localhost:5432/revision", autocommit=True
)
register_vector(conn)


def search(words: str, top_k: int):
    vector = model.encode(words, normalize_embeddings=True)
    sql = "SELECT content FROM lesson10_chunks ORDER BY embedding <=> %s LIMIT %s"
    rows = conn.execute(sql, (vector, top_k)).fetchall()
    found: list[Any] = []
    for row in rows:
        found.append(row[0])
    return found


question = "Is order A-1042 eligible for money back?"


def split_question(question: str):
    ask = (
        "Break this question into short search phrases, one per line. Keep a specific item like an order number in its own phrase, and the policy or rule in another. No numbering.\n\n"
        + question
    )
    reply = llm.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[{"role": "user", "content": ask}],
        temperature=0,
        reasoning_effort="low",
        max_tokens=500,
    )
    return reply.choices[0].message.content.splitlines()


# chunks = search("order A-1042", 1) + search("money back", 2)

chunks: list[str] = []
for phrase in split_question(question):
    print("Phrase:", phrase)
    for chunk in search(phrase, 2):
        if chunk not in chunks:
            chunks.append(chunk)

all_chunks = search(question, 310)
print("Total chunks:", len(all_chunks))

position = 1
for chunk in all_chunks:
    if "Refunds" in chunk:
        print("Refund rule rank:", position)
    position = position + 1

context = ""
number = 1
for chunk in chunks:
    context = context + "[" + str(number) + "] " + chunk + "\n"
    number = number + 1

rule = "Answer using only the context and today's date. You may combine facts and compare dates to work out the answer. After each fact, give the number of the line where it is written, like [1]. Today's date has no number. If a fact you need is missing, say only: I don't know."
today = "Today's date: 28 December"

prompt = rule + "\n\n" + today + "\n\nContext:\n" + context + "\nQuestion: " + question
print(prompt)
print("-----")

reply = llm.chat.completions.create(
    model="openai/gpt-oss-20b",
    messages=[{"role": "user", "content": prompt}],
    temperature=0,  # అంటే మోడల్ క్రియేటివ్‌గా ఊహించకుండా, ప్రతిసారీ దాదాపు ఒకే రకమైన, ఎక్కువ అవకాశం ఉన్న సమాధానం ఇచ్చేలా చేసే సెట్టింగ్.
    reasoning_effort="low",
    max_tokens=500,
)
# print("Answer:", reply.choices[0].message.content)
# Rule + chunks + question ఒకే prompt లో పంపుతున్నాం. ఇదే Generate.

answer = reply.choices[0].message.content
print("Answer:", answer)

number = 1
for chunk in chunks:
    if "[" + str(number) + "]" in answer:
        print("Source", number, ":", chunk)
    number = number + 1
