# AI Lab

A FastAPI app and a few scripts I build while learning AI engineering, one lesson at a time.
See [ROADMAP.md](ROADMAP.md) for the full plan and progress, and [notes/](notes/) for lesson notes.

**Stack:** Python · FastAPI · Groq · Pydantic · Redis · PostgreSQL + pgvector · OpenSearch · fastembed · pypdf

## Setup

You need Python 3.12, Docker and a [Groq API key](https://console.groq.com/keys).

```powershell
# 1. Start Redis, PostgreSQL (with pgvector) and OpenSearch (http://localhost:9200, security off: dev only)
docker compose up -d

# 2. Create a virtual environment and install packages
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Add your Groq key to a .env file (it is git-ignored)
"GROQ_API_KEY=your-key-here" | Out-File -Encoding utf8 .env

# 4. Run the API
uvicorn main:app --reload --env-file .env
```

Open http://localhost:8000/docs to try every endpoint from the browser.

## API endpoints (`main.py`)

| Method | Path | Lesson | What it does |
|--------|------|--------|--------------|
| POST | `/chat` | 1, 6 | Chat with memory. History is kept in Redis (24 h, last 20 messages); tokens and cost are logged to PostgreSQL. |
| POST | `/chat/stream` | 2 | Same chat, but the reply streams back token by token. History is kept in memory only. |
| POST | `/extract` | 3 | Resume text → typed JSON (`ResumeData`) using a strict JSON schema. |
| POST | `/agent` | 4 | Tool-calling loop (max 5 rounds) with weather, order-status and exchange-rate tools. |
| POST | `/classify` | 5 | Support ticket → category, priority, summary. `prompt_version` picks the vague `v1` or the improved `v2` prompt. |
| GET | `/sessions/{session_id}` | 6 | Shows the saved chat history for a session. |
| GET | `/usage/summary` | 6 | Total requests, tokens, cost and average latency from the `llm_usage` table. |

Example:

```powershell
curl.exe -X POST http://localhost:8000/chat -H "Content-Type: application/json" `
  -d '{\"session_id\": \"s1\", \"message\": \"What is an index in PostgreSQL?\"}'
```

## Scripts

| File | Lesson | What it does | Run |
|------|--------|--------------|-----|
| `test_prompts.py` | 5 | Small eval: scores prompt `v1` vs `v2` on test tickets, including a prompt-injection case. Needs the API running. | `python test_prompts.py` |
| `embeddings_demo.py` | 7 | Embeds a few sentences and prints similarity scores between them. | `python embeddings_demo.py` |
| `semantic_search.py` | 7 | In-memory semantic search over an FAQ list, compared with keyword search. | `python semantic_search.py` |
| `pg_load.py` | 8 | Embeds the FAQ list and saves it to a pgvector `faq` table. | `python pg_load.py` |
| `pg_search.py` | 8 | Asks questions and finds the closest FAQs with a pgvector similarity query. Run `pg_load.py` first. | `python pg_search.py` |
| `chunk_demo.py` | 9 | Reads a PDF page by page and shows how each page is cut into chunks. `ingest_pdf.py` also imports its functions. | `python chunk_demo.py` |
| `ingest_pdf.py` | 9 | Reads a PDF, chunks it, embeds each chunk and saves it to the `doc_chunks` table with its file name, page and chunk number. | `python ingest_pdf.py my.pdf` |
| `search_docs.py` | 9 | Asks questions about the ingested PDF and prints the best chunks with their page numbers. Run `ingest_pdf.py` first. | `python search_docs.py` |
| `os_ingest.py` | 10 | Creates the OpenSearch `doc_chunks` index (text field for BM25 + vector field) and the `hybrid-pipeline` (min-max, 0.3 keyword / 0.7 semantic), then chunks, embeds and stores a PDF. | `python os_ingest.py my.pdf` |
| `os_search.py` | 10 | Asks questions and prints keyword, semantic and hybrid results side by side. Run `os_ingest.py` first. | `python os_search.py` |
| `hybrid_compare.py` | 10 | Compares keyword, semantic, min-max hybrid and reciprocal-rank fusion results. Run `os_ingest.py` first. | `python hybrid_compare.py` |

Re-running `ingest_pdf.py` on the same file keeps the old chunks (`ON CONFLICT DO NOTHING`). After you change the chunk settings, delete the old rows first: `DELETE FROM doc_chunks WHERE source = 'my.pdf';`

`os_ingest.py` deletes and recreates the whole OpenSearch index on every run, so it holds one PDF at a time.

Embeddings use fastembed's default model, `BAAI/bge-small-en-v1.5` (384 numbers per text). It downloads on first run.

## Configuration

Settings are constants at the top of each file:

- `MODEL` in `main.py`: the Groq model used by every endpoint.
- `REDIS_URL`, `PG_DSN`: match `docker-compose.yml` (user, password and database are all `app` / `app` / `ailab`).
- `PRICE_INPUT_PER_M`, `PRICE_OUTPUT_PER_M`: used to work out cost per call. Check Groq's pricing page if they change.

## Progress

10 of 26 lessons done. Phase 1 (LLM APIs) and Phase 2 (embeddings and search) are complete.
Next: lesson 11, first RAG: search documents → answer with citations (`POST /ask`).
