# AI Lab

What I build while learning AI engineering, one lesson at a time. The main project is **Ask Your Docs**: upload a PDF, ask questions, and get answers with citations, limited to the documents you are allowed to see.

See [notes/](notes/) for lesson notes and [ROADMAP.md](ROADMAP.md) for the lesson plan.

**Stack:** Python · FastAPI · Groq · PostgreSQL + pgvector · fastembed · SQS (ElasticMQ) · Streamlit · Redis · OpenSearch · Docker · Kubernetes · GitHub Actions

## Ask Your Docs

```
upload PDF → API saves it → SQS queue → worker: chunk + embed → PostgreSQL (pgvector)

question → vector search (permissions filtered in SQL) → rerank → LLM → answer with [1] citations
```

- **Retrieval:** up to 10 candidates by vector similarity, then a cross-encoder reranker keeps the best 4.
- **Refusals:** if nothing passes the thresholds, or the documents don't have the answer, it says it couldn't find it.
- **Permissions:** you see your own documents and shared ones; an admin sees all.

> **Demo only:** `/login` takes an email with no password, so anyone can log in as any user. Don't expose this app publicly.

### Run it

You need Docker and a [Groq API key](https://console.groq.com/keys).

```powershell
# Add your Groq key to a .env file (it is git-ignored)
Set-Content -Encoding ascii .env "GROQ_API_KEY=your-key-here"

docker compose up -d --build postgres sqs api worker ui
```

| Service | Address |
|---------|---------|
| UI | http://localhost:8501 |
| API docs | http://localhost:8000/docs |
| Queue web UI | http://localhost:9325 |

Demo users: `naveen@example.com`, `hima@example.com`, `admin@example.com`.

[db/schema.sql](db/schema.sql) creates the tables and users, but only when the database volume is new.

### Endpoints (`rag_app.py`)

| Method | Path | Login | What it does |
|--------|------|-------|--------------|
| POST | `/login` | No | Email → JWT, valid for 1 hour. |
| POST | `/documents` | Yes | Upload a PDF as `private` or `shared`. Returns at once; the worker processes it. |
| GET | `/documents` | Yes | List the documents you can see. |
| GET | `/documents/{doc_id}` | Yes | Status of one document: `queued`, `processing`, `retrying`, `ready` or `failed`. |
| POST | `/ask` | Yes | Question → answer, sources, tokens and latency. |
| GET | `/health`, `/ready` | No | Liveness and readiness checks. |

### Evals

With the stack running and the Python environment active (see below):

```powershell
python evals/seed.py                # upload the test resume and wait until it is ready
python evals/run_eval.py baseline   # saves evals/results/baseline.json
python evals/test_judge.py          # check that the LLM judge grades correctly
```

- Cases are in [evals/cases.json](evals/cases.json). They check keywords, citations, refusals, and (with an LLM judge) correctness and faithfulness.
- `run_eval.py` exits with code 1 if any case fails.
- [.github/workflows/eval.yml](.github/workflows/eval.yml) runs the eval on every pull request and push to `main`. It needs a `GROQ_API_KEY` repository secret.
- `seed.py` uploads a new copy of the resume each time it runs.

### Kubernetes (local)

The files in [k8s/](k8s/) run the API (2 pods), worker and UI. PostgreSQL and the queue stay in Docker Compose. The manifests need the `rag-app:latest` image and a secret you create yourself:

```powershell
docker compose build api
docker compose up -d postgres sqs
kubectl create secret generic rag-secrets `
  --from-literal=GROQ_API_KEY=your-key-here `
  --from-literal=JWT_SECRET=a-long-random-string `
  --from-literal=DATABASE_URL=postgresql://app:app@host.docker.internal:5432/ailab
kubectl apply -f k8s/
```

## LLM API exercises (`main.py`)

### Python environment

You need Python 3.12. The scripts and exercises below use it.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

docker compose up -d redis postgres
docker compose stop api             # it also uses port 8000
uvicorn main:app --reload --env-file .env
```

| Method | Path | Lesson | What it does |
|--------|------|--------|--------------|
| POST | `/chat` | 1, 6 | Chat with memory. History is kept in Redis (24 h, last 20 messages); tokens and cost are logged to PostgreSQL. |
| POST | `/chat/stream` | 2 | Same chat, but the reply streams back token by token. History is kept in memory only. |
| POST | `/extract` | 3 | Resume text → typed JSON (`ResumeData`) using a strict JSON schema. |
| POST | `/agent` | 4 | Tool-calling loop (max 5 rounds) with weather, order-status and exchange-rate tools. |
| POST | `/classify` | 5 | Support ticket → category, priority, summary. `prompt_version` picks the vague `v1` or the improved `v2` prompt. |
| GET | `/sessions/{session_id}` | 6 | Shows the saved chat history for a session. |
| GET | `/usage/summary` | 6 | Total requests, tokens, cost and average latency from the `llm_usage` table. |

## Scripts

| File | Lesson | What it does |
|------|--------|--------------|
| `test_prompts.py` | 5 | Scores prompt `v1` vs `v2`, including a prompt-injection case. Needs `main.py` running. |
| `embeddings_demo.py` | 7 | Similarity scores between a few sentences. |
| `semantic_search.py` | 7 | In-memory semantic search, compared with keyword search. |
| `deep_dive1_tests.py` | 7 | Where embeddings struggle: word order, negation, numbers, long text. |
| `pg_load.py`, `pg_search.py` | 8 | Save FAQs to pgvector, then search them. |
| `hnsw_benchmark.py` | 8 | Exact search vs HNSW on 50,000 vectors. Drops and recreates the `bench` table. |
| `chunk_demo.py`, `ingest_pdf.py`, `search_docs.py` | 9 | Chunk a PDF, store it and search it. |
| `chunk_compare.py` | 9 | Compares three chunking strategies. |
| `os_ingest.py`, `os_search.py` | 10 | Hybrid search in OpenSearch (`docker compose up -d opensearch`). |
| `hybrid_compare.py` | 10 | Keyword, semantic, min-max hybrid and reciprocal-rank fusion side by side. |
| `visualize_rag.py` | 11 | Draws what retrieval does, into `viz/rag_map.html`. |
| `rerank_compare.py`, `score_explorer.py` | 12 | Vector similarity vs reranker scores. |

Notes on the older scripts:

- `ingest_pdf.py` is the lesson 9 version. `/ask` does not see its chunks, so upload through the API or UI instead. It also expects a `doc_chunks` table with a unique constraint, which `db/schema.sql` does not create, so it fails on a new database.
- `os_ingest.py` recreates the whole OpenSearch index on every run, so it holds one PDF at a time.

## Configuration

- [config.py](config.py): database and queue addresses, `JWT_SECRET`, and the `MIN_SIMILARITY` and `MIN_RERANK_SCORE` thresholds. Each can be set with an environment variable.
- `MODEL` in `rag_app.py` and `main.py`: the Groq model each app uses.
- `PRICE_INPUT_PER_M`, `PRICE_OUTPUT_PER_M` in `main.py`: used to work out cost per call.
- Embeddings use `BAAI/bge-small-en-v1.5` (384 numbers per text). Reranking uses `ms-marco-MiniLM-L-6-v2`.

## Progress

Lessons 1–16 of 29 covered. Now on lesson 17: LLM-as-judge and evals in CI.

Still open from earlier lessons: cloud deployment with Terraform (15) and growing the eval set to 30+ questions (16).

| # | Coming up |
|---|-----------|
| 17 | LLM-as-judge + CI, recall@k and MRR |
| 18 | LLM basics: temperature, top-p, tokens, attention, context window |
| 19 | Advanced retrieval: query rewriting, multi-query, contextual retrieval, tables and scanned PDFs, HyDE, GraphRAG |
| 20–22 | Security and guardrails · Langfuse tracing and cost · rate limits, caching, budgets |
| 23 | Fine-tuning vs RAG, LoRA |
| 24–27 | Agent loop and agentic RAG · LangGraph, multi-agent, CrewAI · MCP server · Project 2 |
| 28–29 | Resume and README · mock interviews |
