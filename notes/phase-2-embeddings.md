# Phase 2 Notes: Embeddings and Search

Revision notes for interviews. Examples come from my own code: [embeddings_demo.py](../embeddings_demo.py) and [semantic_search.py](../semantic_search.py).

## Summary

| # | Lesson | Key idea | Status |
|---|--------|----------|--------|
| 7 | What embeddings are | Text → 384 numbers. Close numbers mean similar **topic**. Compare with cosine similarity. | ✅ Done |
| 8 | pgvector | Store vectors in Postgres; `ORDER BY embedding <=> query LIMIT k`; an HNSW index makes it fast | ✅ Done |
| 9 | Reading PDFs + chunking | Split documents into pieces the right size to embed | ⬜ |
| 10 | Hybrid search (OpenSearch) | Combine keyword search and meaning search | ⬜ |

**Setup:** `fastembed` with `BAAI/bge-small-en-v1.5`. It runs locally on the CPU through ONNX Runtime, with no API key, no GPU and no PyTorch. Each text becomes **384 numbers**, and each text can be at most **512 tokens**.

---

## 7. What embeddings are

### The big idea: a map of meaning

An **embedding** is a list of numbers that gives a text a location on a "map of meaning". Texts with similar meanings get locations close together.

```
            ▲
            │   "refund request"  •  • "get my money back"
            │
            │                      • "payment failed"
            │
            │                                   • "weather in Hyderabad"
            │   • "app crashing"
            │   • "app closes suddenly"
            └──────────────────────────────────────────▶
```

A normal map uses 2 numbers (latitude and longitude). My model uses **384**. You can't picture 384 directions, but the rule is the same: **close means similar.**

### What the numbers mean

```
"I love this app" → [-0.055 -0.019  0.017 -0.069 -0.032 -0.004  0.04  0.014 ...]  (384 numbers)
```

- **No single number means anything on its own.** The meaning exists only in all 384 numbers together.
- Don't read the numbers. Only **compare** them.
- The vector's norm (its length) is **1.0**. This model normalizes every vector, so every text sits on the surface of a sphere and only the **direction** differs.

### Cosine similarity

Cosine similarity measures how much two arrows point the same way.

```
   same direction        90° apart           opposite
   A ──▶                 A ──▶               A ──▶
   B ──▶                 B ↑                 ◀── B
   cos = 1.0             cos = 0.0           cos = -1.0
```

```python
def cosine(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
```

Dividing by the lengths means only the angle counts. When vectors are already length 1, as here, `np.dot(a, b)` gives the same result.

### Real scores from my model

```
0.80  'bank'                         <-> 'river bank'
0.78  'How do I get my money back?'  <-> 'Refund request for my order'
0.77  'Payment failed'               <-> 'Payment succeeded'
0.74  'My app keeps crashing'        <-> 'The application closes suddenly'
0.72  'I love this app'              <-> 'I hate this app'
0.69  'bank'                         <-> 'HDFC bank account'
0.44  'Mera paisa kat gaya'          <-> 'Money was deducted from my account'
0.34  'How do I get my money back?'  <-> "What's the weather in Hyderabad?"
```

What each result teaches:

| Result | Lesson |
|--------|--------|
| "money back" ↔ "refund" = **0.78**, with no shared words | Embeddings understand **synonyms**. Keyword search can't do this, and it's the main reason embeddings exist. |
| "love" ↔ "hate" = **0.72**, "failed" ↔ "succeeded" = **0.77** | Embeddings capture **what a text is about (topic)**, not **what it says (stance)**. They're good for *finding related text* and bad for judging sentiment, negation or yes/no. Use an LLM for those. |
| "bank" ↔ "river bank" (0.80) > "bank" ↔ "HDFC bank account" (0.69) | A single word has no context, so the model falls back on shared words. **Embed full sentences or paragraphs, never single words.** |
| Hinglish = **0.44**, near the unrelated pair (0.34) | The model is **English-only**. Hindi, Hinglish and Telugu text lands almost randomly, so that kind of data needs a **multilingual** model. |
| Unrelated = **0.34**, not 0 | Real scores mostly fall between ~0.3 and 0.9. **Scores only mean something compared with each other.** Never hard-code a threshold like "> 0.8 = match" without testing on your own data. |

### How the model learned this (no PyTorch needed)

The model was trained on millions of **pairs of texts that belong together**: question and answer, title and article, paraphrases.
- **Pull together:** related pairs move close on the map.
- **Push apart:** random unrelated texts move far away.

That's why opposites stay close. "Payment failed" and "Payment succeeded" both appear in payment contexts, and nothing in training pushed them apart.

### How semantic search works (`semantic_search.py`)

```
ONCE (indexing):   each FAQ ──embed──▶ vector ──▶ store it
EVERY QUESTION:    question ──embed──▶ vector ──compare with every stored vector──▶ top-k
```

Rules:
1. **Use the same model** for documents and questions. Different models put text on different maps, so their vectors can't be compared.
2. Embed documents **once** and store the vectors. Only the question is embedded at search time.
3. Comparing with **every** vector is O(n). That's fine for 8 FAQs and far too slow for 10 million, so lesson 8 adds an **index** that finds near vectors without checking them all.
4. fastembed has `query_embed()` for questions and `passage_embed()` for documents. Some models are trained to treat the two differently.

**Semantic vs keyword search**

| | Keyword search | Semantic search |
|--|----------------|-----------------|
| "money back" finds "refund"? | ❌ No shared words | ✅ |
| Exact IDs like "A100" or "UPI-4471"? | ✅ | ❌ Often weak |
| Can tell "failed" from "succeeded"? | ✅ Different words | ❌ Same topic |

Each is good where the other is weak, which is why lesson 10 combines them (hybrid search).

### Choosing an embedding model

| Option | Runs | Cost | Trade-off |
|--------|------|------|-----------|
| fastembed + bge-small-en (mine) | Laptop CPU | Free | Light and fast, but English-only and mid quality |
| sentence-transformers | Laptop | Free | Huge choice of models, but needs PyTorch |
| Ollama (`nomic-embed-text`) | Local server | Free | One more service to run |
| OpenAI / Cohere / Voyage / Google | API | Paid | Better quality, but costs money and your text leaves your machine |
| Bigger local models (bge-large, multilingual-e5) | Laptop | Free | Better or multilingual, but slower and bigger vectors |

**How to choose (interview answer):** language, quality **on your own data** (run an eval), cost, privacy, vector size (storage and speed), and max input length.

### Telugu recap: తెలుగులో సారాంశం

- **Embedding** = ఒక text కి "అర్థాల మ్యాప్" లో address (384 numbers).
- దగ్గరగా ఉంటే అర్థం దగ్గరగా ఉంది. **Cosine similarity** తో పోలుస్తాం.
- Embeddings **topic** ని పట్టుకుంటాయి, **stance** ని కాదు. అందుకే "love", "hate" దగ్గరగా వస్తాయి.
- ఒక్క word కాదు, **పూర్తి sentence** ని embed చేయాలి.
- ఈ model **English మాత్రమే**. తెలుగు లేదా హిందీ కోసం multilingual model కావాలి.
- Documents కి, questions కి **ఒకే model** వాడాలి.

### Interview questions with short answers

**What is an embedding?**
A fixed-length list of numbers that represents a text's meaning. Similar meanings get nearby vectors.

**How do you compare two embeddings?**
Cosine similarity, the angle between the vectors. For normalized vectors it's the same as the dot product.

**Why use embeddings over keyword search?**
They match meaning, not words, so "money back" finds "refund". Keyword search is still better for exact IDs, names and codes, which is why production uses hybrid search.

**What are embeddings bad at?**
Negation and stance ("failed" vs "succeeded"), exact identifiers, single words without context, and languages the model wasn't trained on.

**Can you mix embedding models?**
No. Every model has its own vector space. Changing models means re-embedding every document.

**Is "similarity > 0.8" a good relevance rule?**
No. Score ranges differ per model and per dataset. Rank by score, then tune any cut-off with an eval on real data.

**Local model or embedding API?**
Local is free and private but needs hardware and is often lower quality. An API is higher quality and needs no hardware, but costs money and sends your data out. Choose by privacy rules, scale, budget and eval results.

**Why does input length matter?**
The model reads at most 512 tokens and cuts off the rest. Long documents must be **chunked** before embedding (lesson 9).

### Experiments to try

1. `"Reset my password"` ↔ `"I forgot my login details"`. Guess the score first.
2. `"I did NOT receive my refund"` ↔ `"I received my refund"`. Expect it to be high (the negation problem).
3. `"నా డబ్బు కట్ అయింది"` ↔ `"Money was deducted from my account"`. Expect it to be low (English-only model).
4. In `semantic_search.py`, switch to `query_embed` and `passage_embed` and see whether the ranking changes.

---

## 8. pgvector: store and search embeddings in PostgreSQL

Code: [pg_load.py](../pg_load.py) (embed and save once) and [pg_search.py](../pg_search.py) (search).

### The big idea

In lesson 7, the vectors lived in a Python list. They were lost on every run, and Python compared the question with every vector itself. Now **Postgres stores the vectors and finds the nearest ones.**

```
pg_load.py   (once):          FAQ text ──embed──▶ vector ──INSERT──▶ faq table
pg_search.py (every question): question ──embed──▶ vector ──SELECT … ORDER BY distance LIMIT 3──▶ top 3
```

Only the **question** is embedded at search time. Documents are embedded once and stored.

### Setup

```yaml
postgres:
  image: pgvector/pgvector:pg16   # the plain postgres:16 image does NOT include pgvector
```

```sql
CREATE EXTENSION IF NOT EXISTS vector;     -- once per database

CREATE TABLE IF NOT EXISTS faq (
    id         SERIAL PRIMARY KEY,
    content    TEXT NOT NULL UNIQUE,
    embedding  VECTOR(384) NOT NULL        -- must match the model's size exactly
);
```

- `VECTOR(384)` is a new column type added by the extension.
- **The size must match the model.** bge-small gives 384 numbers. Inserting a 768-number vector fails with an error.
- Change models later and you have to **re-embed everything**, possibly with a new column size.

### Inserting vectors

```python
def to_pg_vector(numbers) -> str:
    return "[" + ",".join(str(float(x)) for x in numbers) + "]"   # "[0.1,0.2,...]"

await conn.execute(
    """INSERT INTO faq (content, embedding) VALUES ($1, $2::vector)
       ON CONFLICT (content) DO NOTHING""",
    text, to_pg_vector(vec),
)
```

- asyncpg doesn't know the `vector` type, so I send it as **text** like `"[0.1,0.2]"` and cast it with `::vector`. (The `pgvector` Python package can register the type so numpy arrays work directly.)
- `UNIQUE` plus `ON CONFLICT DO NOTHING` makes the loader **safe to re-run**: no duplicates. This property is called **idempotent**.
- One `INSERT` per row is fine for 9 FAQs. For thousands, use `executemany` or `COPY`, which are much faster.

### The three distance operators

| Operator | Meaning | Smaller = closer? |
|----------|---------|-------------------|
| `<=>` | **Cosine distance** (what I use) | ✅ |
| `<->` | Euclidean (L2) distance, a straight line | ✅ |
| `<#>` | **Negative** inner product (dot product × −1) | ✅ |

All three are **distances**: 0 means identical, and smaller means closer.

```
cosine similarity = 1 − cosine distance
```

My vectors are normalized (length 1), so all three give the **same ranking**. Cosine is the safe default.

### The search query

```sql
SELECT content,
       1 - (embedding <=> $1::vector) AS similarity    -- turn distance back into similarity for display
FROM faq
WHERE 1 - (embedding <=> $1::vector) >= $2              -- MIN_SIMILARITY = 0.6
ORDER BY embedding <=> $1::vector                       -- closest first
LIMIT $3                                                -- TOP_K = 3
```

- **`ORDER BY` the raw distance (`embedding <=> q`), not the similarity expression.** A vector index (below) can only speed up `ORDER BY <column> <operator> <value> LIMIT k`.
- **`MIN_SIMILARITY` is a cut-off for "no good answer".** If nothing passes it, I print "No relevant answer found" instead of returning a bad match. This matters for RAG: better to say "I don't know" than answer from the wrong document.
- 0.6 is not a magic number. In lesson 7, unrelated pairs scored ~0.34 and related ones ~0.7–0.8. **Tune it with real questions** (an eval).

### Indexes: exact vs approximate search (must know for interviews)

My table has **no vector index yet**, so Postgres compares the question with **every row**. This is **exact search**: perfect results, but O(n). That's fine for 9 rows and too slow for millions.

A vector index gives **approximate nearest neighbour (ANN)** search. It's much faster, but it can occasionally miss a true match.

| Index | How it works (simple) | Good | Bad |
|-------|-----------------------|------|-----|
| **HNSW** | A layered graph that jumps toward the nearest neighbours | Fast, high recall, can be built on an empty table | Slower to build, uses more memory |
| **IVFFlat** | Splits vectors into clusters (`lists`) and searches only the nearest clusters | Faster to build, less memory | Build it **after** loading data; lower recall |

```sql
-- the operator class MUST match the operator used in queries
CREATE INDEX ON faq USING hnsw (embedding vector_cosine_ops);   -- for <=>
-- vector_l2_ops for <->, vector_ip_ops for <#>
```

- **Recall** is the share of the *true* top-k results that the index actually returns. ANN trades a little recall for a lot of speed.
- HNSW tuning: `SET hnsw.ef_search = 100;` searches more of the graph. That gives better recall but slower queries (default 40).
- With a `WHERE` filter, approximate search can return **fewer than k rows**, because the index finds candidates first and the filter removes some afterwards.

### Why vectors in Postgres? (vs a dedicated vector DB)

| | pgvector (Postgres) | Dedicated vector DB (Pinecone, Qdrant, Weaviate, Milvus) |
|--|---------------------|-----------------------------------------------------------|
| Extra system to run | ❌ No, it's the DB you already have | ✅ Yes |
| Join vectors with users, permissions, metadata | ✅ Plain SQL | Harder, metadata filters only |
| Transactions, backups, one source of truth | ✅ | Separate |
| Very large scale (hundreds of millions of vectors) | Possible, needs tuning | Built for it |

**Interview answer:** start with pgvector when you already use Postgres and have up to a few million vectors. It's simpler, and permission filtering is just SQL (lesson 14). Move to a dedicated vector DB when scale or latency needs prove it.

### Gotchas

- `CREATE EXTENSION vector` fails on the plain `postgres` image. Use `pgvector/pgvector:pgNN`.
- Load and search must use the **same model**. My `pg_search.py` has a comment saying exactly that.
- Store **which model** made each embedding (a `model` column). When you upgrade models, you'll know which rows to re-embed.
- `to_pg_vector` is copied in both files. Later, move it into one shared module.

### Telugu recap: తెలుగులో సారాంశం

- **pgvector** = Postgres లో vectors ని store చేసి, దగ్గర vectors ని వెతికే extension.
- `VECTOR(384)` column size, model size కి **సరిగ్గా సరిపోవాలి.**
- `<=>` = cosine **distance**. చిన్నది అంటే దగ్గరగా ఉంది. **similarity = 1 − distance.**
- Documents ని **ఒక్కసారే** embed చేసి save చేస్తాం. Search టైమ్ లో question ని మాత్రమే embed చేస్తాం.
- Index లేకపోతే ప్రతి row తో compare చేస్తుంది (exact, slow). **HNSW index** వేస్తే fast అవుతుంది, కానీ approximate.
- `MIN_SIMILARITY` = సరైన జవాబు లేకపోతే "తెలియదు" అని చెప్పడానికి.

### Interview questions with short answers

**How do you store embeddings in Postgres?**
With the pgvector extension: a `VECTOR(n)` column, where n is the model's size. Embed documents once at write time and only embed the query at search time.

**What's the difference between `<=>`, `<->` and `<#>`?**
Cosine distance, Euclidean distance, and negative inner product. All three are "smaller is closer". For normalized vectors they give the same ranking.

**Exact vs approximate nearest neighbour search?**
Exact compares the query with every vector: perfect recall, O(n). ANN indexes like HNSW and IVFFlat skip most vectors: much faster, with slightly lower recall.

**HNSW or IVFFlat?**
HNSW is usually the default: better speed and recall, and it can be built before the data exists. IVFFlat builds faster and uses less memory, but has to be built after loading data and has lower recall.

**Why might a vector query not use the index?**
The `ORDER BY` isn't `column <op> value` with a `LIMIT`, or the index's operator class doesn't match the operator (an index built with `vector_l2_ops` won't help `<=>`), or the table is too small for the planner to bother.

**Why have a minimum similarity threshold?**
So the system can say "no relevant answer" instead of returning the closest but wrong document. Tune the threshold on real queries.

**pgvector or a dedicated vector DB?**
pgvector when you already run Postgres and need joins, permissions and transactions at moderate scale. A dedicated DB at very large scale or for special features.

**What happens when you change the embedding model?**
Old and new vectors are on different "maps". Every document must be re-embedded, and the column size may change. Store the model name per row.

### Experiments to try

1. Add `CREATE INDEX ON faq USING hnsw (embedding vector_cosine_ops);` and run `EXPLAIN` on your search query. With 9 rows, Postgres will probably still choose a sequential scan, because the table is too small for an index to help.
2. Set `MIN_SIMILARITY` to 0.8 and then 0.4. Which questions now get "No relevant answer" or wrong answers?
3. Ask `"cashback kab milega"` (Hinglish). Does it pass 0.6? (Lesson 7 says probably not.)

## 9. Reading PDFs + chunking

_To fill after lesson 9._

## 10. Hybrid search

_To fill after lesson 10._
