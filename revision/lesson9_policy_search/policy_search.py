import sys
import psycopg
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

from groq import Groq


DB_URL = "postgresql://revision:revision@localhost:5432/revision"

MAX_CHARS = 150  # biggest chunk we allow
MIN_SIMILARITY = 0.3

# model = SentenceTransformer("all-MiniLM-L6-v2")
model = SentenceTransformer("BAAI/bge-small-en-v1.5")

llm = Groq()

conn = psycopg.connect(DB_URL, autocommit=True)
conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
register_vector(conn)
conn.execute("""
    CREATE TABLE IF NOT EXISTS policy_chunks (
        id          SERIAL PRIMARY KEY,
        source      TEXT,
        title       TEXT,
        content     TEXT,
        embedding   vector(384)
    )
""")


def embed(texts):
    return model.encode(texts, normalize_embeddings=True)


def split_by_words(sentence):
    pieces = []
    current = ""
    for word in sentence.split(" "):
        if current == "":
            current = word
        elif len(current) + 1 + len(word) <= MAX_CHARS:
            current = current + " " + word
        else:
            pieces.append(current)
            current = word
    pieces.append(current)
    return pieces


# ---------- STEP 1: cut the document ----------
def split_long_text(text):
    sentences = []
    for sentence in text.split(". "):
        if len(sentence) > MAX_CHARS:  # ఒక్కటే 300 దాటిందా?
            sentences = sentences + split_by_words(sentence)  # words దగ్గర cut
        else:
            sentences.append(sentence)  # మామూలుగా వెయ్యి

    chunks = []
    current = ""
    for sentence in sentences:
        if current == "":  # bag ఖాళీనా?
            current = sentence  # length చూడకుండా వేసేస్తుంది
        elif len(current) + len(sentence) <= MAX_CHARS:  # length check ఇక్కడ మాత్రమే
            current = current + ". " + sentence
        else:
            chunks.append(current + ".")
            current = sentence  # ఇక్కడ కూడా length చూడదు
    chunks.append(current)
    return chunks


def make_chunks(document):
    result = []
    for section in document.split("## "):  # every "## " starts a new section
        section = section.strip()
        if section == "":
            continue
        lines = section.split("\n")
        title = lines[0]  # first line = title
        body = " ".join(lines[1:])  # remaining lines = text
        for piece in split_long_text(body):
            result.append((title, piece))
    return result


def write_context(document, title, content):
    prompt = "Document:\n" + document
    prompt = prompt + "\n\nSection: " + title
    prompt = prompt + "\n\nChunk:\n" + content
    prompt = prompt + "\n\nWrite one short sentence that says what this chunk is about."
    prompt = prompt + " Use only facts from the document. Return only the sentence."

    response = llm.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        reasoning_effort="low",
        max_tokens=500,
    )
    answer = response.choices[0].message.content
    if not answer:
        return ""
    return answer.strip()


# ---------- STEP 2: save the chunks ----------
def ingest(filename):
    with open(filename, encoding="utf-8") as file:
        document = file.read()

    chunks = make_chunks(document)

    texts = []
    for title, content in chunks:  # loop 1: numbers కి ముందు
        texts.append(title + ": " + content)

    vecs = embed(texts)  # ఇక్కడ numbers అవుతాయి

    with conn.transaction():
        conn.execute("DELETE FROM policy_chunks WHERE source = %s", (filename,))
        for i in range(len(chunks)):
            title, content = chunks[i]
            conn.execute(
                "INSERT INTO policy_chunks (source, title, content, embedding) VALUES (%s, %s, %s, %s)",
                (filename, title, content, vecs[i]),
            )

    for title, content in chunks:  # loop 2: print మాత్రమే
        print(title, "|", len(content), "characters")
    print("Chunks saved:", len(chunks))


def rewrite_question(question):
    prompt = "A customer asked an online shop this question:\n" + question
    prompt = prompt + "\n\nRewrite it using the words a shop policy would use."
    prompt = prompt + " Keep the same meaning. Return only the new question."

    response = llm.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        reasoning_effort="low",
        max_tokens=500,
    )
    answer = response.choices[0].message.content
    if not answer:
        return question  # LLM ఖాళీగా ఇస్తే, అసలు question వాడు
    return answer.strip()


# ---------- STEP 3: search ----------
def ask(question):
    question_vec = embed([question])[0]
    # new_question = rewrite_question(question)
    # print("New question:", new_question)
    # question_vec = embed([new_question])[0]
    rows = conn.execute(
        """
        SELECT source, title, content, 1 - (embedding <=> %s) AS similarity
        FROM policy_chunks
        ORDER BY embedding <=> %s
        LIMIT 5
        """,
        (question_vec, question_vec),
    ).fetchall()

    print("Question:", question)
    found = False
    for source, title, content, similarity in rows:
        if similarity >= MIN_SIMILARITY:
            found = True
            print()
            print("Score:", round(similarity, 3))
            print("From:", source, ">", title)
            print("Text:", content)
    if not found:
        print("I don't know. Nothing in the policy matches.")


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "ingest":
        ingest(sys.argv[2])
    elif command == "ask":
        ask(sys.argv[2])
    elif command == "test":
        big = "the customer must keep the original box and " * 9
        print("Sentence length:", len(big))
        for chunk in split_long_text(big):
            print("Chunk length:", len(chunk))
