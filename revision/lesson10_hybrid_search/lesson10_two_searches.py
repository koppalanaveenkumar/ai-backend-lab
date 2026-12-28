import sys
import psycopg
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")
conn = psycopg.connect(
    "postgresql://revision:revision@localhost:5432/revision", autocommit=True
)
register_vector(conn)


def keyword_search(words):
    query = conn.execute(
        "SELECT websearch_to_tsquery('english', %s)::text", (words,)
    ).fetchone()[0]
    query = query.replace("&", "|")
    return conn.execute(
        """
        SELECT id, content
        FROM lesson10_chunks
        WHERE to_tsvector('english', content) @@ %s::tsquery
        ORDER BY ts_rank(to_tsvector('english', content), %s::tsquery) DESC
        LIMIT 5
        """,
        (query, query),
    ).fetchall()


def meaning_search(words):
    question_vec = model.encode([words], normalize_embeddings=True)[0]
    return conn.execute(
        """
        SELECT id, content
        FROM lesson10_chunks
        
        ORDER BY embedding <=> %s
        LIMIT 5
        """,
        (question_vec,),
    ).fetchall()


def rrf(keyword_rows, meaning_rows):
    marks = {}  # chunk id -> మొత్తం marks
    texts = {}  # chunk id -> text
    for rows in [keyword_rows, meaning_rows]:  # ఒక్కో list తీసుకో
        position = 1
        for chunk_id, content in rows:
            marks[chunk_id] = marks.get(chunk_id, 0) + 1 / (60 + position)
            texts[chunk_id] = content
            position += 1

    results = []
    for chunk_id in marks:
        results.append((marks[chunk_id], texts[chunk_id]))
    results.sort(reverse=True)  # ఎక్కువ marks ముందు
    return results[:5]


def show(name, rows):
    print(name)
    position = 1
    for chunk_id, content in rows:
        print("  ", position, "|", content)
        position = position + 1
    print()


question = sys.argv[1]
print("Question:", question)
print()
keyword_rows = keyword_search(question)
meaning_rows = meaning_search(question)
show("KEYWORD", keyword_rows)
show("MEANING", meaning_rows)

print("HYBRID")
for score, content in rrf(keyword_rows, meaning_rows):
    print("  ", round(score, 4), "|", content)
