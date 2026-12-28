import sys
import psycopg

conn = psycopg.connect(
    "postgresql://revision:revision@localhost:5432/revision", autocommit=True
)


def keyword_search(words):
    # & = అన్ని words ఉండాలి,  | = ఏదో ఒకటి ఉన్నా చాలు
    query = conn.execute(
        "SELECT websearch_to_tsquery('english', %s)::text", (words,)
    ).fetchone()[0]
    query = query.replace("&", "|")

    return conn.execute(
        """
        SELECT id, content, ts_rank(to_tsvector('english', content), %s::tsquery) AS score
        FROM lesson10_chunks
        WHERE to_tsvector('english', content) @@ %s::tsquery
        ORDER BY score DESC
        LIMIT 3
        """,
        (query, query),
    ).fetchall()


words = sys.argv[1]
rows = keyword_search(words)
print("Search words:", words)
print("Results:", len(rows))
for chunk_id, content, score in rows:
    print("Score:", round(score, 3), "|", content)
