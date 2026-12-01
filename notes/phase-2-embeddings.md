# Phase 2 Notes: Embeddings and Search

Revision notes for interviews. Examples come from my own code: [embeddings_demo.py](../embeddings_demo.py) and [semantic_search.py](../semantic_search.py).

## Summary

| # | Lesson | Key idea | Status |
|---|--------|----------|--------|
| 7 | What embeddings are | Text → 384 numbers. Close numbers mean similar **topic**. Compare with cosine similarity. | ✅ Done |
| 8 | pgvector | Store vectors in Postgres; `ORDER BY embedding <=> query LIMIT k`; an HNSW index makes it fast | ✅ Done |
| 9 | Reading PDFs + chunking | Split documents into pieces the right size to embed, and keep the page number of each piece | ✅ Done |
| 10 | Hybrid search (OpenSearch) | Run BM25 and vector search together, normalise both scores to 0–1, then mix them with weights | ✅ Done |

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

### Recap: embeddings in 11 points

A second pass over lessons 7–9, with the scores I measured myself.

**1. What is an embedding?**
A list of numbers that represents the meaning of a text. My model uses **384 numbers**.

**2. How does the model learn meaning?**

- **Training** (done once, by the people who made the model): it was shown millions of sentence pairs. Similar ones were pulled closer together and unrelated ones were pushed apart, like arranging friends at a party.
- **Using it** (what I do): `model.embed()` only applies what the model already learned. It doesn't learn anything new from my data.

**3. What are the 384 numbers?**
Hidden features the model invented for itself. People can't read them. I never look at the numbers one by one. I only **compare** embeddings.

**4. Cosine similarity = the direction of two arrows**

- Same direction → **1.0** (same meaning)
- Right angle → **0** (unrelated)
- It measures **direction, not length**, so a short text and a long text on the same topic can still match.

> In practice, unrelated texts score about **0.3–0.5** with this model, not 0 (see point 5).

**5. Each model has its own "normal range" of scores**

| With my model | Score |
|---------------|-------|
| Unrelated | ≈ 0.3 – 0.5 |
| Related | ≈ 0.6 – 0.7 |
| Very similar | ≈ 0.75+ |

- 0.5 does **not** mean "50% similar".
- Test thresholds again for every model and every dataset.

**6. The size limit (about 512 tokens)**
The model silently cuts off any text after the limit. I proved it: a sentence placed after a long block of junk scored **0.42**, because the model never saw it. **Keep chunks within the limit.**

**7. One topic per chunk**
Mixed text gets diluted. I call this the **smoothie problem**: a sentence plus some unrelated junk scored **0.72** against the sentence on its own, when the score should have been high.

**8. What embeddings are bad at (measured)**

| Weakness | Pair | My score |
|----------|------|----------|
| Word order | "dog bites man" ↔ "man bites dog" | **0.98** |
| Negation | "want a refund" ↔ "don't want a refund" | **0.91** |
| Numbers | "5 days" ↔ "50 days" | **0.88** |
| Exact names / IDs | Respo vs Anukta | **0.54** vs **0.50** (can barely tell them apart) |

→ **Fix:** use hybrid search (lesson 10) so exact words still count, and let the chat model read the actual text (RAG, lesson 11).

**9. Choosing a model**

| Choice | Options |
|--------|---------|
| Dimensions | 384 (fast, small) vs 1024+ (more accurate, bigger) |
| Language | English-only vs multilingual |
| Max length | 512 tokens vs 8,000+ tokens |
| Where it runs | Local (free, private) vs API (paid) |

Compare models on the **MTEB leaderboard**, then test the best few on my own data.

**10. Storage maths**

```
384 numbers × 4 bytes (float32) = 1,536 bytes ≈ 1.5 KB per chunk
1M chunks ≈ 1.5 GB · 2M chunks ≈ 3 GB
```

On top of that come the index overhead (HNSW graph) and the chunk text itself.

**11. Changing models = re-embedding everything**
Each model has its own "map", so vectors from two models can't be compared. Store the **model name** with every chunk, so I know which rows to re-embed after an upgrade.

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

### Deep dive: vector databases and HNSW

Code: [hnsw_benchmark.py](../hnsw_benchmark.py). It inserts 50,000 random 384-number vectors, times exact search against HNSW, and measures recall at different `ef_search` values.

**1. Exact search (brute force)**

- Compares the question with **every** vector.
- ✅ 100% accurate · ❌ slow at scale.
- My test: **59 ms for 50K vectors**. That's roughly **6 seconds for 5 million**, because the time grows in a straight line with the row count.

**2. Approximate search (ANN)**

- Checks only a smart subset of the vectors.
- Almost as accurate, and much faster. My test: **3.6 ms, 16× faster**.
- It trades a small loss of accuracy for a big gain in speed.

**3. Recall**

- Recall is the fraction of the **true** top results that the fast search found.
- Example: it found 9 of the true top 10, so recall = 90%.
- Real systems aim for **95–99%**.

**4. HNSW = highways, main roads, local lanes 🛣️**

```
Layer 2:   •───────────────────•                 few points, long jumps (highways)
Layer 1:   •──────•─────•──────•────•            more points (main roads)
Layer 0:   •─•─•─•─•─•─•─•─•─•─•─•─•─•─•         every point, short links (local lanes)
```

- The vectors are arranged in layers.
- Search: start at the top → jump closer → drop down a layer → repeat → find the nearest neighbours.

**5. The 3 HNSW settings**

| Setting | When | Meaning | Default |
|---------|------|---------|---------|
| `m` | build | roads per point | 16 |
| `ef_construction` | build | how carefully the roads are built | 64 |
| `ef_search` | every search | candidates explored | 40 |

→ Higher values = more accurate, but slower and more memory.

**6. `ef_search` (the one I tune most)**

```sql
SET hnsw.ef_search = 100;
```

| `ef_search` | Recall | Time |
|-------------|--------|------|
| 10 | 10% | 3.6 ms |
| 100 | 50% | 8.4 ms |

**7. IVFFlat (the other index type)**

- Splits the vectors into groups, like sections in a library.
- Builds faster and uses less memory, but needs the data loaded **first**.
- Default choice: **HNSW**.

**8. The operator must match the index ⚠️**

| Operator | Meaning | Index class |
|----------|---------|-------------|
| `<=>` | cosine | `vector_cosine_ops` |
| `<->` | straight-line (L2) | `vector_l2_ops` |
| `<#>` | inner product | `vector_ip_ops` |

If they don't match, Postgres **silently ignores the index** and runs the slow exact search, with **no error**.

**9. Check that the index is used**

```sql
EXPLAIN SELECT ... ORDER BY embedding <=> ... LIMIT 10;
```

Look for `Index Scan using ...`. `Seq Scan` means the index isn't being used.

**10. The filter + vector search problem**

- HNSW first picks about `ef_search` candidates from **all** the data, then the `WHERE` filter removes some of them.
- So you can get **fewer results than `LIMIT`**.
- Fixes: raise `ef_search` · iterative scan (`SET hnsw.iterative_scan = relaxed_order;`, pgvector 0.8+) · separate tables or partitions per tenant.

**11. Benchmark with realistic data**

- Random vectors are the **worst case**: there are no neighbourhoods, and everything is about equally far apart. That's why my recall was so low.
- Real text embeddings form clusters, so recall is much better.
- **Always test with data like your real data.**

**12. Which database?**

| Use | When |
|-----|------|
| pgvector | You already use PostgreSQL, have up to a few million vectors, and need SQL joins and filters |
| OpenSearch | Hybrid search (BM25 + vectors), large scale |
| Dedicated vector DBs (Pinecone, Qdrant, Weaviate, Milvus) | Very large scale, or you want a managed service |

**Interview tip:** start simple with pgvector, and move only when you hit real limits.

**Bug I hit: `DiskFullError` while building the index**

```
could not resize shared memory segment ... to 533761440 bytes: No space left on device
```

- The disk wasn't full. pgvector builds HNSW **in parallel**, and the workers share the graph in `/dev/shm`. It needed about 509 MB (`maintenance_work_mem = '512MB'`), but Docker gives containers only **64 MB** of `/dev/shm` by default.
- Fix: add `shm_size: 1g` to the postgres service in `docker-compose.yml` and recreate the container. Or run `SET max_parallel_maintenance_workers = 0;` to build with one process in private memory.
- Lesson learned: a container with no `volumes:` loses its data when it's recreated. Postgres now uses a `pgdata` volume.
- Git Bash turns `/dev/shm` into a Windows path. Use `//dev/shm` in `docker exec` commands.

## 9. Reading PDFs + chunking

Code: [chunk_demo.py](../chunk_demo.py) (read and chunk), [ingest_pdf.py](../ingest_pdf.py) (chunk, embed, save) and [search_docs.py](../search_docs.py) (search).

### The big idea

In lesson 8, each FAQ was one short sentence, so one text gave one vector. A real document is pages long, and **you can't embed a whole document as one vector**, for three reasons:

1. **Length limit.** The model reads at most 512 tokens and silently drops the rest.
2. **Meaning gets diluted.** A vector is roughly the *average* meaning of its text. One vector for a whole resume means "a resume" and matches nothing well.
3. **Citations.** To answer "where did you find this?", you need the page the text came from.

So the document is cut into **chunks**, and every chunk gets its own vector plus **metadata** saying where it came from.

```
ingest_pdf.py (once):  PDF ──read──▶ pages ──chunk──▶ chunks + (source, page, chunk_index) ──embed──▶ doc_chunks table
search_docs.py:        question ──embed──▶ vector ──nearest chunks──▶ "0.50 [resume.pdf, page 2, chunk 3] ..."
```

### Step 1: read the PDF (pypdf)

```python
reader = PdfReader(path)
for page_number, page in enumerate(reader.pages, start=1):   # start=1: people count pages from 1
    text = page.extract_text() or ""                          # None for pages with no text layer
    text = " ".join(text.split())                             # squash line breaks and extra spaces
```

What can go wrong with PDF text:

| Problem | Why | Fix |
|---------|-----|-----|
| Empty text | The PDF is a **scanned image**: there are no letters, only pixels | OCR (Tesseract, AWS Textract) |
| Mixed-up order | Two-column layouts and tables are read line by line across the columns | Layout-aware tools (pdfplumber, unstructured, Docling) |
| Repeated junk | Headers, footers and page numbers on every page | Strip lines that repeat on every page |
| Lost structure | `" ".join(text.split())` also removes the line breaks that marked headings and paragraphs | Clean less aggressively if you want to split by section |

**Always print what you extracted before you embed it.** That's what `chunk_demo.py` is for. Bad text in means bad search out.

### Step 2: chunk the text

My chunker cuts by **character count**, with **overlap**, and never cuts a word in half:

```python
def chunk_text(text, chunk_size=800, overlap=150):
    ...
    end = start + chunk_size
    last_space = text.rfind(" ", start, end)     # move back to the last space
    ...
    start = end - overlap                        # next chunk repeats the last `overlap` characters
```

```
text:     [========== chunk 0 ==========]
                              [== overlap ==][======= chunk 1 =======]
```

- **Overlap** keeps a sentence that falls on a boundary whole in at least one chunk. With `overlap=0`, a sentence cut in half lands in two chunks, and neither half has the full meaning.
- `next_start if next_start > start else end` makes sure the loop **always moves forward**. Without it, a long word with no spaces could make it loop for ever.
- **Characters are not tokens.** For English, 1 token ≈ 4 characters, so 800 characters ≈ 200 tokens. That's well under the 512-token limit. Production code often counts tokens directly.

### Choosing a chunk size

| Chunk size | Good | Bad |
|------------|------|-----|
| **Small** (100–300 chars) | Each vector has one clear topic, so precise matches and high scores | A chunk can lose its context ("He led it" — who? led what?). More rows to store and search. |
| **Large** (1500+ chars) | Keeps context together | Meaning gets diluted, so low scores. RAG sends more irrelevant text to the LLM, which costs tokens. |

Common starting point: **~500–1000 characters (or 200–500 tokens) with 10–20% overlap**. Then **tune it with an eval** on real questions, the same as `MIN_SIMILARITY`.

### Chunking strategies (from simple to smart)

| Strategy | How it works | When |
|----------|--------------|------|
| **Fixed size** (mine) | Every N characters or tokens, plus overlap | Simple baseline. Works on any text. |
| **Recursive** | Split by paragraph first; if a piece is too big, by sentence; then by word | Good default for normal prose (LangChain's `RecursiveCharacterTextSplitter`) |
| **By structure** | Split on headings, sections, Markdown `#`, HTML tags | Documents with clear sections: **resumes**, manuals, legal docs |
| **Semantic** | Embed sentences and start a new chunk when the meaning changes | Long text with no structure. Slower and costlier. |

### Metadata: the part that makes citations possible

```sql
CREATE TABLE IF NOT EXISTS doc_chunks (
    id          SERIAL PRIMARY KEY,
    source      TEXT NOT NULL,          -- file name
    page        INT NOT NULL,           -- page number
    chunk_index INT NOT NULL,           -- position within the page
    content     TEXT NOT NULL,
    embedding   VECTOR(384) NOT NULL,
    UNIQUE(source, page, chunk_index)
);
```

- `source` + `page` let the answer say **"resume.pdf, page 2"**. In lesson 11 (RAG), the LLM cites these.
- Later, the same columns are used for **filters**: search only one document, one owner, one date range (lessons 12 and 14).
- `UNIQUE(source, page, chunk_index)` makes the loader safe to re-run without duplicates.

### My real result

```
Ask about your document: What is his education?
  0.50  [resume.pdf, page 2, chunk 3]
  signing and leading AI-enabled backend products ... EDUCATION Rayalaseema University | Associate of Arts ...
```

- ✅ The **right chunk** was found, with its page number.
- ⚠️ The score of **0.50** only just passed `MIN_SIMILARITY = 0.5`, for two reasons:
  - The chunk is mostly about the **previous section**, and education is only a small part of it, so the meaning is diluted.
  - A question ("What is his education?") is worded differently from a resume line ("EDUCATION Rayalaseema University | ...").
- **Lesson:** fixed-size chunks cut across sections. A resume has clear headings, so **splitting by section** would give an "education" chunk that is only about education.

### Gotchas

- **`ON CONFLICT DO NOTHING` keeps stale chunks.** Change the chunk size, re-run, and the new chunk 3 has the same key as the old chunk 3, so the old text stays and the new text is silently dropped. Delete first: `DELETE FROM doc_chunks WHERE source = 'resume.pdf';`. (Production: re-ingest a whole document inside one transaction, delete then insert.)
- **Chunks never cross pages.** I chunk each page on its own, so a section that starts on page 1 and ends on page 2 is split in two. That's the price of exact page numbers.
- `source` stores the path **exactly as typed**. `resume.pdf` and `./resume.pdf` become two different documents.
- `to_pg_vector` is now copied into **four** files. Move it into one shared module.
- PDFs like resumes contain **personal data**. Keep them out of git (`*.pdf` is in `.gitignore`).

### Telugu recap: తెలుగులో సారాంశం

- పెద్ద document ని **ఒకే vector** గా embed చేయలేం: 512 tokens limit ఉంది, అర్థం కలిసిపోతుంది, page number కూడా తెలియదు.
- అందుకే document ని **chunks** గా కోసి, ప్రతి chunk కి ఒక vector ఇస్తాం.
- ప్రతి chunk తో **source, page, chunk_index** save చేస్తాం. దీని వల్ల జవాబు ఎక్కడ నుండి వచ్చిందో చెప్పగలం (citation).
- **Overlap** = ఒక sentence రెండు chunks మధ్య కోసుకుపోకుండా కాపాడుతుంది.
- చిన్న chunks = ఖచ్చితమైన match, కానీ context పోతుంది. పెద్ద chunks = context ఉంటుంది, కానీ అర్థం కలిసిపోతుంది.
- Resume లాంటి documents ని **sections (headings) ప్రకారం** కోస్తే బాగుంటుంది.

### Interview questions with short answers

**Why do we chunk documents before embedding?**
Embedding models have an input limit (512 tokens here), one vector for a long text dilutes its meaning, and small chunks let you cite the exact page and send only relevant text to the LLM.

**How do you choose a chunk size?**
Start around 200–500 tokens with 10–20% overlap, then tune with an eval on real questions. Smaller is more precise but loses context; larger keeps context but dilutes meaning and costs more tokens in RAG.

**What is chunk overlap for?**
So text on a chunk boundary appears whole in at least one chunk. Too little and boundary sentences are cut in half; too much and you store and retrieve near-duplicates.

**What chunking strategies do you know?**
Fixed-size, recursive (paragraph → sentence → word), structure-based (headings, sections) and semantic (split where the meaning changes). Use structure when the document has it.

**What metadata do you store with each chunk, and why?**
Source document, page, position, and usually owner, date and doc type. It powers citations, filters, permission checks and clean re-ingestion.

**A PDF returns empty text. Why?**
It's probably a scanned image with no text layer. You need OCR.

**How do you update a document that changed?**
Delete all of its old chunks and insert the new ones in one transaction. Re-inserting with `ON CONFLICT DO NOTHING` would keep stale text.

**Characters or tokens for chunk size?**
Tokens are what the model actually limits, so they're more exact. Characters are simpler and fine when you stay well under the limit (800 chars ≈ 200 tokens).

### Experiments to try

1. Set `chunk_size=400, overlap=80`, delete the old rows, re-ingest, and ask "What is his education?" again. Does the score go up?
2. Set `chunk_size=100`. Ask "Where does he work now?" Do the chunks still make sense on their own?
3. Split by resume headings instead: cut the text before words like `EXPERIENCE`, `SKILLS`, `EDUCATION`. Compare the scores.
4. Try `model.query_embed([q])` for the question and `model.passage_embed(chunks)` for the chunks. Does the ranking change?
5. Set `TOP_K = 5` (the Phase 2 checkpoint asks for the 5 best chunks).

### Deep dive: chunking strategies

Code: [chunk_compare.py](../chunk_compare.py). It compares fixed-size chunks with by-section chunks on my resume, scored with test questions.

**1. Why chunking matters**

- Bad chunking is the **#1 reason RAG gives bad answers**.
- The model reads only about 512 tokens, and mixed topics get diluted (the smoothie problem).

**2. The 5 strategies**

| Strategy | How it works | Best for |
|----------|--------------|----------|
| Fixed size | Cut every N characters (+ overlap) | Quick start, plain text |
| Sentence-based | Pack whole sentences up to N characters | Articles, emails |
| Recursive | Paragraphs → sentences → words (biggest break first) | General default |
| Structure-aware | Split by headings, sections, job entries | Resumes, manuals, policies, docs |
| Semantic | Split where the meaning changes | Long text with no structure (advanced) |

**3. Clean the text first 🧹**

- Remove page headers and footers that repeat on every page.
- Remove odd PDF symbols (icon characters that show up as empty boxes).
- Fix broken hyphens: "customer- verification" → "customer verification".
- Squash extra spaces.

**4. Contextual header 🏷️**

- Add the section or company name at the start of each chunk:
  `"Respo Financial Capital: Developed Node.js…"`
- This matters most for the pieces of a long section that had to be split.
- Like a label on a lunch box.

**5. Tables 📊**
Keep each row together with its column names: `"Plan: Pro | Price: ₹999 | Users: 5"`.

**6. Small-to-big (parent–child) 🔍**
Search with small chunks (precise), then send the bigger section they came from to the chat model (more context).

**7. Common chunking bugs (I found these)**

| Bug | Fix |
|-----|-----|
| A heading on its own as a chunk | Merge it into the next section |
| A word cut in half at the overlap ("ssues") | Start the overlap at a space |
| Split pieces lose their label | Add a contextual header |
| A section that's too long (1,499 chars) | Split it further, e.g. by bullet points |

**8. Measure with test questions**

- **Top-1:** is the #1 result the right chunk?
- **Hit@3:** is the right chunk in the top 3?
- Compare strategies with numbers, not guesses.

**9. ⚠️ A score can lie**

- Fixed size scored 4/4, but its chunks were mixed (half Anukta, half Respo).
- A test like "the phrase is inside the chunk" rewards big, messy chunks.
- ✅ **Always read the actual results, not just the score table.**
- Better tests: check **which section** came back, and allow several valid answers.

**10. My result**

| | Fixed size | By section |
|--|-----------|------------|
| Test score | 4/4 (inflated) | 3/4 |
| Precision | ❌ mixed | ✅ clean |
| Avg chunk size | 778 chars | 551 chars (fewer tokens) |

→ **By section is better for RAG**, even though its test score was lower.

## 10. Hybrid search (OpenSearch)

Code: [os_ingest.py](../os_ingest.py) (create the index and pipeline, then chunk, embed and store) and [os_search.py](../os_search.py) (keyword vs semantic vs hybrid, side by side).

### The big idea

Lesson 7 showed that each search is good where the other is weak:

- **Keyword search (BM25)** finds exact words: names, IDs, tech terms like `FastAPI`. It finds **nothing** when the question uses different words.
- **Semantic search (vectors)** finds meaning ("where does he work" → the experience section), but it's weak on exact terms.

**Hybrid search runs both and merges the results.** OpenSearch can do both in one engine: a `text` field for BM25 and a `knn_vector` field for vectors, in the same document.

```
os_ingest.py:  PDF ──chunk──▶ chunks ──embed──▶ { content (text), embedding (knn_vector), source, page } ──▶ doc_chunks index
os_search.py:  question ─┬─▶ match on content   (BM25)    ─┐
                         └─▶ knn on embedding   (vectors) ─┴─▶ hybrid-pipeline: normalise + 0.3/0.7 mix ──▶ top 3
```

### Setup (docker-compose)

```yaml
opensearch:
  image: opensearchproject/opensearch:3
  environment:
    - discovery.type=single-node          # one node, no cluster
    - DISABLE_SECURITY_PLUGIN=true        # plain http, no password: dev only!
    - DISABLE_INSTALL_DEMO_CONFIG=true
    - "OPENSEARCH_JAVA_OPTS=-Xms512m -Xmx512m"   # cap memory; Java uses a lot by default
  ports:
    - "9200:9200"
```

OpenSearch is used over plain **HTTP + JSON**. I used `httpx`, not a client library, so every request is visible.

### Step 1: the index mapping (like `CREATE TABLE`)

```python
http.put(f"/{INDEX}", json={
    "settings": {"index.knn": True},               # turn on vector search for this index
    "mappings": {"properties": {
        "source":      {"type": "keyword"},        # exact value, for filters (not analysed)
        "page":        {"type": "integer"},
        "chunk_index": {"type": "integer"},
        "content":     {"type": "text"},           # analysed into words → BM25
        "embedding": {
            "type": "knn_vector",
            "dimension": 384,                       # must match the model, like VECTOR(384)
            "method": {"name": "hnsw", "space_type": "cosinesimil", "engine": "lucene"},
        },
    }},
})
```

| Field type | What OpenSearch does with it | Used for |
|------------|------------------------------|----------|
| `text` | Splits into lowercase words and builds an **inverted index** (word → list of docs) | BM25 keyword search |
| `keyword` | Stores the whole value as-is | Exact filters, e.g. `source = "resume.pdf"` |
| `knn_vector` | Builds an **HNSW graph** (same idea as lesson 8) | Nearest-neighbour search |

### Step 2: the search pipeline (how the two scores are merged)

```python
http.put(f"/_search/pipeline/{PIPELINE}", json={
    "phase_results_processors": [{
        "normalization-processor": {
            "normalization": {"technique": "min_max"},
            "combination": {"technique": "arithmetic_mean",
                            "parameters": {"weights": [0.3, 0.7]}},   # [keyword, semantic]
        }
    }],
})
```

**Why normalise?** The two scores are on different scales:

| Search | My real scores | Range |
|--------|----------------|-------|
| BM25 | 0.932, 0.438 | 0 to no upper limit. It depends on how rare the word is and how long the chunk is. |
| Vector (lucene cosinesimil) | 0.72 – 0.84 | 0 to 1 |

Adding them as they are lets whichever has bigger numbers win. **Min-max** maps each list onto 0–1 first:

```
normalised = (score − min) / (max − min)       → the best hit in each list becomes 1.0
hybrid     = 0.3 × keyword_norm + 0.7 × semantic_norm
```

A chunk that one search didn't find gets **0** from that search.

### Step 3: the hybrid query

```python
body = {"size": TOP_K, "_source": {"excludes": ["embedding"]},     # don't send back 384 numbers
        "query": {"hybrid": {"queries": [
            {"match": {"content": q}},                              # 1st → weight 0.3
            {"knn": {"embedding": {"vector": vec, "k": 10}}},       # 2nd → weight 0.7
        ]}}}
http.post(f"/{INDEX}/_search", params={"search_pipeline": PIPELINE}, json=body)
```

- The weights are matched to the queries **by position**. Swap the order of the queries and you've swapped the weights.
- Without `?search_pipeline=...`, a `hybrid` query has no normaliser to merge the scores, so you don't get the mixed ranking.

### My real results

```
Q: Where does he work now?
  KEYWORD (BM25)      (nothing)
  SEMANTIC (vectors)  0.773 [page 1, chunk 2]  PROFESSIONAL EXPERIENCE ...
  HYBRID (both)       0.700 [page 1, chunk 2]  PROFESSIONAL EXPERIENCE ...

Q: What is his education?
  KEYWORD (BM25)      0.932 [page 2, chunk 2]   (the only chunk with the word "education")
  SEMANTIC (vectors)  0.738 [page 2, chunk 2]
  HYBRID (both)       1.000 [page 2, chunk 2]

Q: FastAPI
  KEYWORD (BM25)      0.438 [page 1, chunk 0], 0.438 [page 1, chunk 2], 0.423 [page 1, chunk 1]
  SEMANTIC (vectors)  0.837 [page 1, chunk 2], 0.798 [page 1, chunk 4], ...
  HYBRID (both)       1.000 [page 1, chunk 2]
```

What each result teaches:

| Result | Lesson |
|--------|--------|
| "Where does he work now?": keyword finds **nothing**, hybrid still answers | The question shares no words with the resume ("work" ≠ "EXPERIENCE"). The vector side rescues it. **This is the reason hybrid search exists.** |
| Its hybrid score is exactly **0.700** | 0.3 × 0 (keyword found nothing) + 0.7 × 1.0 (top semantic hit) = 0.700. You can check the maths by hand. |
| "education": both agree, so **1.000** | Top in both lists → 0.3 × 1 + 0.7 × 1 = 1.0. When both searches agree, you can trust the result more. |
| BM25 "education" = **0.932**, but "FastAPI" only **0.438** | BM25 rewards **rare** words (IDF). "education" is in one chunk, so it's a strong signal. "FastAPI" is in many chunks, so each match is weak and the scores are almost tied. |
| Semantic scores are close together (0.738, 0.722, 0.720), but hybrid spreads them out (1.0 vs 0.33 vs 0.29) | Min-max **stretches** small differences. After normalisation, the top hit in **each list** is 1.0, even when every result is poor. |

### Gotchas

- **Hybrid scores are relative, not absolute.** Each list's best hit becomes 1.0 before mixing, so you can't use a cut-off like lesson 8's `MIN_SIMILARITY = 0.6` on them. For "no good answer", check the raw vector score, or use a reranker (lesson 12).
- **An OpenSearch vector score is not the cosine.** For `cosinesimil`, score = (1 + cosine) / 2. My 0.738 means cosine ≈ 0.48, close to lesson 9's 0.50 from pgvector for the same question. Same model, same answer, different scale.
- **`os_ingest.py` deletes the whole index on every run.** Ingesting a second PDF wipes the first one. Production: create the index only if it's missing, then delete that document's old chunks before re-inserting them (the same rule as lesson 9).
- **`_refresh`.** New documents only become searchable after a refresh (about once a second by default). Without the refresh, `_count` straight after indexing can show 0.
- **One `PUT` per chunk** is fine for 8 chunks. For thousands, use the `_bulk` API.
- `k` in the knn query is how many neighbours to fetch. `size` is how many results to return. In the hybrid query, `k: 10` gives the normaliser more candidates than the 3 results shown.
- `DISABLE_SECURITY_PLUGIN=true` means anyone who can reach port 9200 can read and delete everything. Use it only on your own laptop.
- `_source: {"excludes": ["embedding"]}` keeps responses small. Otherwise every hit returns 384 floats.

### pgvector (lesson 8) vs OpenSearch

| | pgvector | OpenSearch |
|--|----------|------------|
| Vector search | ✅ HNSW / IVFFlat | ✅ HNSW (lucene or faiss engine) |
| Keyword search | Postgres full-text (`tsvector`), which is basic | ✅ BM25, analysers, synonyms, typo tolerance: what it's built for |
| Hybrid in one query | You write the SQL and score mixing yourself | ✅ `hybrid` query + search pipeline |
| Joins, transactions, permissions | ✅ Plain SQL | ❌ No joins. Filters only. |
| Extra system to run | ❌ No | ✅ Yes, and it's memory hungry |

**Interview answer:** if you already run Postgres and keyword search is a "nice to have", use pgvector. Use OpenSearch or Elasticsearch when keyword quality matters (logs, product search, legal text) or you're already running it.

### Telugu recap: తెలుగులో సారాంశం

- **Keyword search (BM25)** = exact words ని వెతుకుతుంది. Words మారితే ("work" vs "EXPERIENCE") ఏమీ దొరకదు.
- **Semantic search** = అర్థాన్ని వెతుకుతుంది, కానీ exact names, IDs లో weak.
- **Hybrid** = రెండూ run చేసి, scores ని కలుపుతుంది. ఒకటి fail అయినా రెండోది కాపాడుతుంది.
- రెండు scores వేరు వేరు scales లో ఉంటాయి. అందుకే ముందు **min-max** తో 0–1 కి మారుస్తాం, తర్వాత **0.3 / 0.7 weights** తో కలుపుతాం.
- Hybrid score **relative** మాత్రమే. ప్రతి list లో top result 1.0 అవుతుంది, కాబట్టి దానితో threshold పెట్టలేం.
- BM25 **అరుదైన words** కి ఎక్కువ score ఇస్తుంది (IDF).

### Interview questions with short answers

**What is BM25?**
A keyword-ranking formula. A chunk scores higher when it contains the query words often (term frequency), when those words are rare across all chunks (IDF), and when the chunk is short. It's the default ranking in OpenSearch and Elasticsearch.

**What is an inverted index?**
A map from each word to the list of documents that contain it, like the index at the back of a book. It's what makes keyword search fast.

**Why hybrid search instead of only vectors?**
Vectors miss exact terms (IDs, names, error codes, product numbers), and keywords miss synonyms and rephrasing. Hybrid covers both, and it usually beats either one alone on real evals.

**Why do you need to normalise before combining?**
BM25 has no upper limit and vector scores sit in 0–1, so the raw numbers aren't comparable. Min-max (or z-score) puts both on the same scale before weighting.

**What is Reciprocal Rank Fusion (RRF)?**
Another way to merge: use each result's **rank**, not its score. score = Σ 1 / (k + rank), with k ≈ 60. It needs no normalisation and no weight tuning, so it's a strong, simple default. OpenSearch supports it with a `score-ranker-processor`.

**How do you choose the weights (0.3 / 0.7)?**
Not by guessing: run an eval with real questions (lesson 16) and pick the mix with the best accuracy. Keyword-heavy data (codes, IDs) needs more keyword weight.

**Can you put a relevance threshold on hybrid scores?**
Not safely. Min-max makes each list's top hit 1.0 even when nothing is relevant. Use the raw vector score, a reranker's score, or let the LLM say "I don't know".

**`text` vs `keyword` field?**
`text` is split into words for full-text search. `keyword` is stored whole for exact matches, filters, sorting and aggregations.

### Experiments to try

1. Swap the weights to `[0.7, 0.3]` (re-run `os_ingest.py` to update the pipeline) and ask "Where does he work now?" again. Predict the hybrid score first (answer: 0.300).
2. Search an exact term that appears in only one chunk, like a company name or a certificate. Compare how far ahead BM25's top hit is with the gap between the semantic scores.
3. Change `"technique": "min_max"` to `"z_score"` and see whether the hybrid order changes.
4. Ingest a second PDF and check whether the resume chunks are still there (`_count`). Then change `os_ingest.py` to create the index only if `GET /doc_chunks` returns 404.
5. Set `TOP_K = 5` to meet the Phase 2 checkpoint (the 5 best chunks with page numbers).

### Deep dive: hybrid search

Code: [hybrid_compare.py](../hybrid_compare.py). It shows keyword ranks, semantic ranks, min-max and RRF (mine and OpenSearch's) side by side.

**1. BM25 = smart keyword search**

| Ingredient | Simple meaning |
|------------|----------------|
| Rare words ⭐ | Rare words like "Respo" count a lot. Common words like "the" count almost nothing. |
| Word frequency | More mentions give a higher score, but only up to a limit (**saturation**). |
| Document length | A short, focused chunk beats a long one with the same word. |

→ BM25 rewards **rare words, mentioned a few times, in focused text**.

**2. Analyzer = how text becomes search tokens**

| Word | `standard` | `english` |
|------|------------|-----------|
| Refunds | refunds | refund |
| are | are | _(removed: stop word)_ |
| Processed | processed | process |
| migrating | migrating | migrat |

- `standard` lowercases the text and splits it into words.
- `english` does the same, then removes **stop words** and applies **stemming** (cuts each word to its root).

**3. Why the analyzer matters**

- With `standard`, "refund" does **not** match "refunds" ❌
- With `english`, both become `refund`, so they match ✅
- Use the `english` analyzer for English documents.

**4. Combining method 1: min-max + weights**

Normalise both score lists to 0–1, then take a weighted average (e.g. 30% keyword + 70% semantic).

- ✅ Fine control over the balance
- ❌ You must tune the weights, and outliers can distort the scale
- ❌ Scores are relative to each query (the top result is often 1.000), so a fixed threshold won't work on them

**5. Combining method 2: RRF (Reciprocal Rank Fusion) 🏆**

- It ignores scores and uses only **rank** (position).
- Each list gives a document `1 / (60 + rank)` points, and the points are added up.
- Example: #2 in keyword and #1 in semantic → 1/62 + 1/61 = **0.0325**
- It rewards documents that rank well in **both** lists.
- `k = 60` is the default. A bigger k makes rank matter less; a smaller k gives more power to the top ranks.
- RRF scores are tiny (about 0.03), which is normal.

**6. Min-max vs RRF**

| | Min-max + weights | RRF |
|--|-------------------|-----|
| Uses | Scores | Ranks |
| Tuning | Needs weights | Almost none |
| Outliers | Can distort results | Not affected |
| Use when | You've tested and want control | You're starting out, or score scales are unpredictable |

**7. Choosing weights**

- **Test, don't guess.** Write 20+ questions and try several weight settings.
- Names, codes and IDs ("BigQuery", "A101") → give **keyword** more weight.
- Natural questions ("how do I get my money back?") → give **semantic** more weight.

**8. Simple rule**

Exact words → keyword · Meaning → semantic · Real users ask both → **hybrid** 🎯
