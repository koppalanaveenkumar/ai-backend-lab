# AI Engineering Roadmap

**Goal:** go from backend engineer to AI engineer, with two portfolio projects and interview prep.
**Stack so far:** Python · FastAPI · Groq (`openai/gpt-oss-20b`) · Pydantic

**Progress:** 10 / 26 lessons done · Phase 3 of 6

`▓▓▓▓▓▓▓▓▓▓░░░░░░░░░░░░░░░░` 38%

**Status key:** ✅ Done · 🟡 In progress · ⏭️ Next · ⬜ Not started

---

## Phase 1: LLM APIs

**By the end:** you can call an LLM from an API, stream it, get typed JSON back, and let it call your code.

| #  | Lesson | What you build | Status |
|----|--------|----------------|--------|
| 1  | LLM API basics + chat memory | `POST /chat` with per-session history | ✅ Done |
| 2  | Streaming | `POST /chat/stream` (tokens arrive as they are made) | ✅ Done |
| 3  | Structured JSON output | `POST /extract`: resume text → Pydantic model | ✅ Done |
| 4  | Tool calling: the model calls your Python functions | `POST /agent` with weather, order and exchange-rate tools | ✅ Done |
| 5  | Prompt engineering: system prompts, examples, clear instructions | `POST /classify` with prompt v1 vs v2, scored by `test_prompts.py` | ✅ Done |
| 6  | Production basics: chat history in Redis, token/cost tracking in PostgreSQL | Move `sessions` dict to Redis; log every call's tokens + cost | ✅ Done |

**Checkpoint:** one FastAPI app with all six endpoints, a short README, and no secrets in git.

---

## Phase 2: Embeddings and search

**By the end:** you can turn text into vectors and find the right chunk for a question.

| #  | Lesson | What you build | Status |
|----|--------|----------------|--------|
| 7  | What embeddings are: text → numbers that capture meaning | Compare similarity scores for a few sentences | ✅ Done |
| 8  | pgvector: store and search embeddings in PostgreSQL | `documents` table + top-k similarity query | ✅ Done |
| 9  | Reading PDFs and chunking text | PDF → chunks with page numbers kept | ✅ Done |
| 10 | Hybrid search in OpenSearch (keyword + meaning) | One search that mixes BM25 and vector scores | ✅ Done |

**Checkpoint:** upload a PDF, ask a question, get back the 5 best chunks with page numbers.

---

## Phase 3: RAG + Project 1 (Ask Your Docs)

**By the end:** a deployed app that answers questions from your documents, with citations, and only shows users what they are allowed to see.

| #  | Lesson | What you build | Status |
|----|--------|----------------|--------|
| 11 | First RAG: search documents → answer with citations | `POST /ask` that returns the answer + sources | ⏭️ Next |
| 12 | Better retrieval: reranking + filters | Rerank step; filter by doc type, date, owner | ⬜ |
| 13 | Background PDF processing with an SQS worker | Upload returns at once; a worker chunks and embeds | ⬜ |
| 14 | Permission-aware search (JWT + RBAC) | Search results limited to the user's roles | ⬜ |
| 15 | Deploy with Docker, Terraform, Kubernetes | Running app on the cloud, built from code | ⬜ |

**Checkpoint:** public GitHub repo + live demo link + architecture diagram.

---

## Phase 4: Production quality

**By the end:** you can prove the app is good, safe and affordable, not just that it "seems to work".

| #  | Lesson | What you build | Status |
|----|--------|----------------|--------|
| 16 | Evals: test questions + scoring | A test set of 30+ questions and an accuracy score | ⬜ |
| 17 | LLM-as-judge + evals in CI | Evals run on every pull request; the build fails if the score drops | ⬜ |
| 18 | Security: prompt injection, data leaks | Attack test cases + input/output guards | ⬜ |
| 19 | Tracing (Langfuse) + cost dashboards | Trace every request; see cost per user and per day | ⬜ |
| 20 | Rate limits, caching, budget caps | Per-user limits, a response cache, a hard monthly cap | ⬜ |

**Checkpoint:** an eval report and a cost dashboard screenshot in the Project 1 README.

> You already started this early: `test_prompts.py` is a small eval, and its "ignore all previous instructions" case is a prompt-injection test. Lessons 16 and 18 grow these.

---

## Phase 5: Agents and MCP

**By the end:** you can build an agent that plans, uses tools and recovers from errors, and expose your own tools over MCP.

| #  | Lesson | What you build | Status |
|----|--------|----------------|--------|
| 21 | Agent loop in plain Python | Loop with step limit, tool errors and a stop condition | ⬜ |
| 22 | LangGraph basics | The same agent as a graph, with saved state | ⬜ |
| 23 | Build your own MCP server | MCP server that exposes your RAG search as a tool | ⬜ |
| 24 | Project 2: incident assistant or loan-document agent | Full agent project with evals and tracing | ⬜ |

**Checkpoint:** second repo with demo video, evals and a write-up of design choices.

---

## Phase 6: Career

| #  | Lesson | What you build | Status |
|----|--------|----------------|--------|
| 25 | Resume, GitHub README, project write-ups | Resume bullets with numbers (latency, cost, eval score) | ⬜ |
| 26 | Mock interviews: AI system design questions | 3 practice rounds, e.g. "design a RAG system for 10M docs" | ⬜ |

---

## How to update this file

1. When you finish a lesson, mark it ✅ and set the next one to ⏭️.
2. Update the progress line at the top (lessons done ÷ 26).
3. Tick a phase checkpoint only when it is really done (committed and pushed).
