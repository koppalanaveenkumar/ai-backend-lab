import psycopg

conn = psycopg.connect("postgresql://revision:revision@localhost:5432/revision", autocommit=True)

conn.execute("DROP TABLE IF EXISTS lesson11_gin")
conn.execute("CREATE TABLE lesson11_gin (id SERIAL PRIMARY KEY, content TEXT)")
conn.execute("INSERT INTO lesson11_gin (content) SELECT 'Order A-' || n || ' was delivered on 5 December and paid by UPI.' FROM generate_series(1, 100000) AS n")
conn.execute("ALTER TABLE lesson11_gin ADD COLUMN words tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED")
conn.execute("ANALYZE lesson11_gin")

def check(name: str):
    print(name)
    sql = "EXPLAIN ANALYZE SELECT content FROM lesson11_gin WHERE words @@ websearch_to_tsquery('english', 'A-1042')"
    for row in conn.execute(sql).fetchall():
        print(row[0])

check("BEFORE INDEX")
conn.execute("CREATE INDEX lesson11_gin_index ON lesson11_gin USING GIN (words)")
check("AFTER INDEX")