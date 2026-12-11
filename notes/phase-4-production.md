# Phase 4 Notes: Production Quality

Revision notes for interviews. Examples come from my own code: [evals/run_eval.py](../evals/run_eval.py) and the cases in [evals/](../evals/).

## Summary

| # | Lesson | Key idea | Status |
|---|--------|----------|--------|
| 16 | Evals | A fixed set of test questions with expected answers, scored automatically | ✅ Done |
| 17 | LLM-as-judge + evals in CI | Grade meaning with an LLM; fail the build if a case fails | 🟡 recall@k / MRR run pending |
| 18 | LLM basics | Temperature, top-p, tokens, attention, context window | ✅ Done |
| 20 | Security & guardrails | Prompt injection, guard models, PII | ✅ Concept + demo; app hardening pending |
| 19 | Advanced retrieval | Multi-query, contextual retrieval, tables/OCR, HyDE, GraphRAG | 🟡 contextual and parsing demo runs pending |
| 21 | Tracing + cost | Langfuse spans, latency and ₹ per request | ✅ Demo; app tracing pending |
| 22 | Rate limits, caching, budgets | Protect the service and the bill | ✅ Demo; not in the app yet |
| 23 | Fine-tuning vs RAG, LoRA | Fine-tune for behaviour, retrieve for facts | ✅ Done |

---

## 16. Evals (part 2): the concept + evals at scale

### 1. What is an eval?

- An automatic test that checks whether the AI **still gives good answers**.
- The AI version of unit tests.
- 🏫 The AI is a student, the eval is a fixed exam paper, `expect` is the answer key and the score is the result.

### 2. Why normal tests don't work for AI

| Normal code | AI |
|-------------|----|
| `add(2,3)` is always 5 | The same question gives different wording each time |
| A bug shows as an error or crash | A bug shows as a **wrong answer with status 200** |
| `assert result == expected` | Check meaning: keyword present? Refused when it should? |

### 3. When to run evals

**Change → run the eval → compare → only then deploy.**

| Change | My example |
|--------|------------|
| Threshold | `MIN_RERANK_SCORE` 0 → −10.5: 2/4 → 4/4 |
| Prompt | New rule in `SYSTEM_PROMPT` |
| Model | Groq gpt-oss → NVIDIA Nemotron |
| Chunking | Fixed → section (did fixing Hima break Naveen?) |
| Deployment | Windows Docker image → caught the old threshold |

### 4. Where to run evals

| Where | When |
|-------|------|
| Laptop | While developing |
| CI (GitHub Actions) | Every push; block the merge if the score drops (lesson 17) |
| Before a release | "Is v5 at least as good as v4?" |
| Production | Sample real questions daily (lesson 19) |

### 5. How (4 steps)

1. Questions + expected answers → a cases file.
2. Run them against the **real system**.
3. Check automatically (keyword / refusal).
4. Read the score **and the ❌ cases**.

My command: `python evals/run_eval.py <label>`. It saves `evals/results/<label>.json`, so two runs can be compared.

### 6. Real-world use case

A bank's AI assistant: the prompt was changed to make answers "shorter".

- **Without an eval:** looks fine on 3 manual tests → deployed → customers get "couldn't find".
- **With an eval:** 196/200 → 171/200 → merge blocked, fixed before users saw it.

The point: **catch bad answers before users do.**

### 7. Evals with 1M documents: sample, don't test everything

- 🗳️ An **exit poll**: asking 10,000 well-chosen voters predicts the result for 100 crore.
- Never test every document. Test a **representative sample of questions**.

### 8. Four sources of eval questions

| Source | How | Strength |
|--------|-----|----------|
| Hand-written golden set | Experts write 100–300 Q&As | Highest quality |
| ⭐ Synthetic (LLM-generated) | Pick random chunks → the LLM writes a question each chunk answers | Hundreds quickly; the expected chunk is known |
| Production logs | Sample real questions; thumbs-down → new cases | Real user behaviour |
| Bugs | Every fixed bug → a permanent case | Stops regressions |

Synthetic example: chunk #84213 "Refunds within 7 working days" → Q: "How long do refunds take?" → expected chunk #84213, expect "7". A human reviews a sample of the generated questions.

### 9. Slices: make the sample representative

| Slice | Examples |
|-------|----------|
| Document type | Contracts, HR policies, invoices |
| Question type | Fact, number/date, comparison, summary |
| Unanswerable | Hallucination checks |
| Permissions | User A must not see team B's docs |
| Language | English / Hindi / Telugu |

Report **per slice**: "Overall 92%, invoices 61%" tells you exactly where to fix.

### 10. Two kinds of eval

| | Retrieval eval | Answer eval |
|--|----------------|-------------|
| Checks | Right chunk in the top k? | Is the final answer correct? |
| LLM needed | ❌ | ✅ (generation + judge) |
| Cost | Very cheap | Tokens |
| Size | Thousands | Hundreds |

Most RAG failures with big document sets are **retrieval** failures.

### 11. Tiers

| Tier | Size | When |
|------|------|------|
| Smoke | 20–50 | Every PR (~1 min) |
| Full | 500–2000 | Nightly / pre-release |
| Production monitoring | A sample of real traffic | Continuous |

### 12. What changes at scale vs my small eval

| My eval (8 cases) | At scale |
|-------------------|----------|
| Keyword in the answer | An **LLM judge** checks meaning (lesson 17) |
| Retrieval check: keyword in a returned chunk | The **expected chunk/doc ID** must be in the top k |
| Overall totals only | **Per-slice** scores |
| Run by hand | CI + nightly |

### 13. Watch out

- Generated questions can be **too easy** (they copy the chunk's words), so add paraphrases and review them.
- If you re-chunk, **chunk IDs change** → store the document ID + text span or page, not just the chunk index.
- Don't let one total score **hide a weak slice**.
- Keep **unanswerable questions in every tier**, so a "refuse everything" system can't look good.
- **Refusal detection is a string match.** `is_refusal` looks for `couldn't find` with a straight apostrophe. A model that writes `couldn’t` (curly) or "I don't know" is counted as a hallucination.
- **A short keyword can pass by accident**, e.g. `backend` appears in many chunks.

### 14. Interview-ready lines

**What and why:**
> "Evals are automatic tests for AI quality. Since LLM output varies and failures are silent (a wrong answer with a 200), we grade meaning instead of exact text, and run the eval on every prompt, model, data or config change before deploying."

**At scale:**
> "With a million documents you evaluate a representative sample: a hand-written golden set, LLM-generated questions from sampled chunks so the expected source is known, real production questions (especially thumbs-down ones), and every past bug. I cover slices like document type, question type, unanswerable and permission cases, and report per slice. Retrieval evals are cheap and run on thousands of cases; answer evals use an LLM judge on hundreds. A smoke set runs on every PR, and the full set nightly."

### Telugu recap: తెలుగులో సారాంశం

- **Eval** = AI కి పెట్టే fixed exam paper. జవాబులు ఇంకా సరిగ్గా వస్తున్నాయా అని automatic గా check చేస్తుంది.
- AI తప్పు చేస్తే error రాదు, **200 తో తప్పు జవాబు** వస్తుంది. అందుకే అర్థాన్ని check చేయాలి.
- ఏ మార్పు చేసినా (prompt, model, threshold, chunking) **eval run చేశాకే deploy**.
- పెద్ద data లో అన్నీ test చేయం, **representative sample** తీసుకుంటాం.
- **Retrieval eval** చవక, **answer eval** కి tokens ఖర్చు.
- Total score ఒక్కటే చూస్తే weak slice కనిపించదు.

### Experiments to try

1. Add a permission case: log in as Hima and ask about Naveen's private resume. It must refuse.
2. Add a Telugu question and see which slice fails.
3. Make `run_eval.py` exit with code 1 when the pass rate drops, ready for CI in lesson 17.

---

## 17. LLM-as-judge + CI + recall@k / MRR

Code: [judge.py](../evals/judge.py), [test_judge.py](../evals/test_judge.py), [run_eval.py](../evals/run_eval.py), [seed.py](../evals/seed.py), [schema.sql](../db/schema.sql) and [eval.yml](../.github/workflows/eval.yml).

### 1. Why a judge?

Keyword checks read **letters**; a judge reads **meaning**.

| Answer to "Summarize his background" | Correct? | Keyword "backend" |
|--------------------------------------|----------|-------------------|
| "Senior engineer focused on server-side systems and cloud" | ✅ | ❌ FAIL |
| "He is not a backend engineer" | ❌ | ✅ PASS |

🏫 A keyword check = a machine marking MCQs. An LLM judge = a teacher marking essays.

### 2. How a judge works

```
question + REFERENCE (answer key) + system ANSWER + rubric → judge LLM → {"verdict": "PASS"/"FAIL", "reason": "..."}
```

- The correctness judge **never sees the documents**; it compares with the reference.
- Rules: a reference answer · PASS/FAIL, not 1–10 · always a reason · JSON output · temperature 0 · **test the judge first**.

### 3. Use the cheapest check that works

| Answer type | Check |
|-------------|-------|
| One fact (university, year) | Keyword |
| Should refuse | Refusal string |
| Summaries, explanations, meaning can flip | LLM judge |

### 4. Judge biases

Leniency · length bias · self-preference · following the rubric too literally.
→ **Calibrate:** test the judge with answers whose verdict you already know (`test_judge.py`).

### 5. My calibration journey ⭐

| Step | Result | Lesson |
|------|--------|--------|
| 1st run | 3/4: failed a correct answer ("missing degree type"); test 4 was right for the wrong reason | The rubric never defined "key fact"; **read the reasons** |
| Fixed tests (one thing each) | Lenient rubric passed an invented master's from IIT | "Extra details are fine" let the invention through |
| Strict rubric | 4/4 on the judge tests, but `summary_judge` failed (true extras), exit 1 | Fixing one problem created a false alarm |
| Two judges | Inventions caught and true summaries pass → **10/10** | **One job per judge** |

### 6. The two judges

| Judge | Question | Compares with | Catches |
|-------|----------|---------------|---------|
| **Correctness** | Are the reference's key facts present? | The reference | Missing or wrong facts, refusals |
| **Faithfulness** | Is every claim supported by the docs? | The retrieved chunks | Invented facts (master's from IIT, wrong year 2015) |

- Faithfulness alone passes a refusal ("no unsupported claims") → **you need both**.
- Faithfulness works in production too (no reference needed).
- Cost: 2 extra LLM calls per judged case → use a sample or a cheaper model at scale.
- When a component's job changes, **update its tests** (test 4 expected the old behaviour).

### 7. Exit codes

- `0` = success, non-zero = failure.
- `sys.exit(1)` when any case fails → CI turns red.
- Check locally in PowerShell: `python evals/run_eval.py; echo "exit code: $LASTEXITCODE"` (in bash it's `$?`; PowerShell's `$?` only says True or False).

### 8. What CI is

**Continuous Integration:** on every push or PR, a robot builds the code and runs the tests.
🏭 A factory quality gate: every commit passes through, and defects are stopped.

| Word | Meaning |
|------|---------|
| Workflow | `.github/workflows/eval.yml` |
| Trigger | `on: pull_request` + push to `main` |
| Runner | A fresh, empty Ubuntu machine |
| Steps | Commands in order; exit ≠ 0 → stop, red ❌ |
| Secret | `GROQ_API_KEY` (Settings → Secrets → Actions) |

### 9. CI forces reproducibility

| Needed | Before (manual) | Now (from the repo) |
|--------|-----------------|---------------------|
| Tables + pgvector + users | psql by hand | `pg_dump --schema-only` → `db/schema.sql`, mounted in `/docker-entrypoint-initdb.d/` (runs only on a fresh DB) |
| A document to search | UI upload | `evals/seed.py` uploads and polls until ready |
| API key | `.env` | GitHub secret → `.env` written in a step |

### 10. My workflow steps

```
checkout → .env from secret → docker compose up (postgres sqs api worker)
→ wait for /ready → setup Python → pip install → seed.py → run_eval.py
→ upload results (if: always()) → logs (if: failure())
```

- `if: always()` = save the results even when the eval fails (when you need them most).
- `if: failure()` = print logs only when something broke.

### 11. My CI results

| Run | Result |
|-----|--------|
| `main` | ✅ Green in ~1m37s (the image build is the slowest step, 1m13s) |
| PR with `MIN_RERANK_SCORE` default `"0"` | ❌ 3/10, exit 1 |
| Restored | ✅ Green (a PR run shows the PR title, not the latest commit message) |

### 12. Reading a red run (diagnosing without opening code)

| Signal | Meaning |
|--------|---------|
| All answerable → `FALSE_REFUSAL` | The whole pipeline is refusing |
| Retrieval hit rate 0/5 | Retrieval returned nothing → not the prompt or the model |
| Avg tokens 0 | The LLM was never called → layer 1 (threshold) |

→ "A retrieval threshold is too strict," found in **~2 minutes** (vs 30 minutes in K8s).

### 13. recall@k and MRR (concept; run pending)

🔎 Google search: recall@k = "was the right page on the first page?"; MRR = "how high up?"

- **recall@k** = questions with the right chunk in the top k ÷ answerable questions.
- **MRR** = average of 1 ÷ rank (rank 1 → 1.0, 2 → 0.5, 3 → 0.33, not found → 0).

| Metric | Answers | Used for |
|--------|---------|----------|
| recall@k | Is the answer reachable? | Choosing k |
| MRR | Is it ranked high? | Proving the reranker helps |

Mine uses "the chunk contains the keyword" as a stand-in. At scale, store the expected chunk or document ID.

### 14. Watch out

- A judge is only as good as its **rubric + reference**.
- **Right verdict + wrong reason = a hidden bug.**
- Strict rubrics → false alarms → people stop trusting CI.
- **My judge uses the same model as my RAG** (`openai/gpt-oss-20b`), which invites self-preference bias.
- **Real resume in the repo:** keep the repo private; companies use fake test documents.
- Branch protection on private repos may need a paid GitHub plan; the red ❌ still warns you.
- Every PR run spends Groq tokens → smoke set on PRs, full set nightly.
- Use `docker compose exec -T` when redirecting output to a file.

### 15. Interview-ready lines

**Judge:**
> "For open answers I use LLM-as-judge with a reference and a PASS/FAIL rubric returning JSON with a reason. I calibrated mine with known cases and found the rubric let invented facts through; a stricter rubric then failed correct summaries. So I split it into a correctness judge against the reference and a faithfulness judge against the retrieved chunks. That caught an invented degree and a wrong year while passing true summaries."

**CI:**
> "The eval runs in GitHub Actions on every PR. A fresh runner starts Postgres, the queue, the API and the worker with Docker Compose, loads the schema from a pg_dump file and seeds a test document, then runs the eval, which exits non-zero on any failure. When I set the rerank threshold to 0 on a branch, the PR went red at 3/10; retrieval hit rate 0 and zero tokens pointed straight to the threshold."

**Metrics:**
> "I track recall@k to know whether the right chunk is reachable, and MRR to know how high it ranks, which is how I measure whether the reranker is actually helping."

### Telugu recap: తెలుగులో సారాంశం

- **Keyword check** అక్షరాలను చూస్తుంది, **LLM judge** అర్థాన్ని చూస్తుంది.
- రెండు judges: **correctness** (reference తో), **faithfulness** (documents తో).
- Judge ని కూడా **test చేయాలి**. Verdict సరైనా reason తప్పైతే bug ఉన్నట్టే.
- **CI** = ప్రతి PR మీద eval automatic గా run అవుతుంది, fail అయితే red ❌.
- **recall@k** = సరైన chunk వచ్చిందా? **MRR** = ఎంత పైన వచ్చింది?

### Experiments to try

1. Run the recall@k and MRR script with the reranker on and off. Which number changes more?
2. Give `test_judge.py` a very long, wrong answer. Does length fool the judge?
3. Use a different model for the judge and compare the verdicts.

---

## 18. LLM basics: sampling, tokens, attention, context window

Code: [temperature_demo.py](../temperature_demo.py), [token_demo.py](../token_demo.py) and [history_cost.py](../history_cost.py).

### Part A: Temperature and top-p

#### 1. How the model picks each word

It gives every possible next token a probability, then draws one.

🎲 A lucky-draw box: biryani 0.40 · pizza 0.25 · dosa 0.15 · pasta 0.10 · ice cream 0.06 · rocks 0.04

#### 2. Temperature: reshape the box

| Token | T=0.5 | T=1 | T=1.5 |
|-------|-------|-----|-------|
| biryani | 0.62 | 0.40 | 0.32 |
| rocks | 0.01 | 0.04 | 0.07 |

- **Low** → the favourite dominates → predictable. T=0 = always the top token (greedy).
- **High** → flatter → varied, but nonsense ("rocks") becomes possible.
- Under the hood: raw scores are divided by T before becoming probabilities.

#### 3. Top-p: throw out the tail

- Keep the **smallest group** of tokens whose probabilities add up to p.
- `top_p=0.9` → biryani + pizza + dosa + pasta (0.90). Ice cream and rocks are removed.
- It adapts: when the model is sure the group is tiny, when unsure it is bigger.
- top-k = keep a fixed k tokens. Simpler, doesn't adapt.
- **Tune one, not both.**

#### 4. My experiments

| Prompt | T=0 | T=0.7 | T=1.5 | T=1.5 + top_p=0.1 |
|--------|-----|-------|-------|-------------------|
| "Name one Indian food" | biryani ×6 | biryani ×6 | biryani ×6 | biryani ×6 |
| "Invent a coffee shop name" | 1 name (brewtique ×6) | 5 names | 6 names, incl. "roasted & brewed mccafepresso gold" | 2 names (brewtique ×5) |

- Temperature only adds variety **where the model is uncertain**. Biryani dominated, so nothing changed.
- A reasoning model decides in its thinking first, so a short final answer varies even less.
- T=1.5 brought in the "rocks" (a weird name mixing in a real brand). Top-p tamed it.
- One variant slipped through `top_p=0.1`: a name is many tokens and the pick happens per token. At one position the top token alone was likely under 10%.
- The script now holds the coffee prompt on `allam-2-7b`, a model that doesn't think first.

#### 5. When to use what

| Task | Temperature |
|------|-------------|
| JSON extraction, classification, LLM judge | 0 |
| RAG answers | 0–0.3 |
| Chat | ~0.7 |
| Brainstorming, creative | 1.0+ |

- T=0 is nearly deterministic, not perfectly (GPU batching, floating point).
- Some reasoning models limit these settings, so test on your model.

### Part B: Tokens, attention, context window

#### 6. Tokens

- Text → sub-word pieces → IDs from a fixed vocabulary (~200k for `o200k_base`).
- 🧩 LEGO bricks: a common word = 1 brick, a rare word = several.
- Why pieces: whole words can't cover everything, and single letters make text too long.
- After tokenizing, each ID becomes a vector (like the lesson 7 embeddings).

#### 7. My token results (`o200k_base`)

| Text | Chars → tokens | Lesson |
|------|----------------|--------|
| Hello, how are you? | 19 → 6 | The space goes with the word (`' how'`) |
| నమస్కారం, మీరు ఎలా ఉన్నారు? | 27 → 11 | "నమస్కారం" = 5 tokens; a common word like `' మీరు'` = 1 |
| Python code | 27 → 10 | Code is tokenized too |
| Rayalaseema University | 22 → 5 | A rare name → Ray+al+ase+ema |
| 1234567890 | 10 → 4 | Digits in groups of 3, one reason LLMs are weak at arithmetic |
| unbelievably | 12 → 3 | un+bel+ievably |

This explains pricing per token, Telugu costing more, and Groq 77 vs NVIDIA 23 tokens (different tokenizers + hidden templates).

#### 8. Attention

- Each word looks at the other words to understand its meaning ("bank" 🏦 vs river bank 🌊).
- 🗣️ A meeting room: each word decides who to listen to.
- "…because it was too tired" → "it" listens mostly to "animal".

| Role | Meaning |
|------|---------|
| Query | What am I looking for? |
| Key | What do I contain? (a name tag) |
| Value | The info I share |

- Query vs every key → attention % → mix of the values.
- Multi-head = several meetings at once (grammar, references, topic). Many layers are stacked.
- When generating, a word only looks **backward**.
- Cost: every token compares with every other → 10× more text ≈ 100× more attention work.
- **KV cache:** past keys and values are saved, so decode only computes the new token. Prefill does the whole input in parallel. Prompt caching reuses saved work for a repeated prefix, e.g. the same system prompt.

#### 9. Context window

- The max tokens per call, **input + output together** (`gpt-oss-20b` ≈ 131k).
- 🗂️ The model's desk: if it's not on the desk, it doesn't exist (the model is stateless).
- Exceed it → an error (often 400 "context length exceeded"), or you must cut content.

| Why bigger isn't automatically better | Detail |
|---------------------------------------|--------|
| Cost | Every input token is paid on every call |
| Speed | More tokens → more attention work |
| Lost in the middle | Models notice the start and end best; middle facts get missed |

→ My RAG sends the 4 best chunks, best one first: cheaper, faster, often more accurate.

#### 10. My history-cost experiment (20 turns)

| | Per call (turns 1, 5, 10, 20) | Total |
|--|-------------------------------|-------|
| No trimming | 17 → 241 → 521 → 1081 (grows every turn) | 10,980 (turns 11–20 alone: 8,290) |
| Keep the last 6 messages | Flat at 174 from turn 5 | 3,177 |

- Trimming saved **71%**.
- Trade-off: the model forgets what's trimmed (your name from turn 1).
- Options: trim, summarise old turns, or store facts separately.

### 11. Watch out

- Don't expect variety from temperature on a question with one obvious answer.
- High temperature in production → odd outputs, even real brand names.
- Count tokens with the model's own tokenizer; counts differ between models.
- Numbers and rare names → many tokens + weaker understanding.
- Big context ≠ good retrieval. Order matters (best chunk first).
- **My app doesn't set temperature yet.** `/ask` in [rag_app.py](../rag_app.py) and the calls in [main.py](../main.py) run at the default. Only [judge.py](../evals/judge.py) and the query rewriter (`expand_query`) set `temperature=0`.
- **`/chat/stream` never trims.** `/chat` keeps the last 20 messages in Redis, but `/chat/stream` still uses the in-memory `sessions` dict, which grows every turn.

### 12. Interview-ready lines

**Sampling:**
> "An LLM outputs a probability for every possible next token. Temperature reshapes it, low for focused and high for varied, while top-p keeps only the smallest set covering p of the probability, cutting the unlikely tail. I use temperature 0 for extraction, classification and LLM judges, and low values for RAG. In my tests, temperature had no effect on 'name an Indian food' because the model was certain, but on 'invent a coffee shop name' it went from 1 name at T=0 to 6 at T=1.5, including a nonsense one, and top-p brought it back to almost one."

**Tokens and attention:**
> "Text is split into sub-word tokens, so pricing is per token, non-English text and rare names cost more, and numbers are split into chunks, which is one reason LLMs struggle with arithmetic. Attention lets each token weigh the others using queries, keys and values, which is how 'it' is linked to 'the animal'. Cost grows roughly with the square of the length, and the KV cache avoids recomputing past tokens."

**Context window:**
> "It's the max input plus output per call. The model is stateless, so history is resent every turn: in my simulation, 20 turns cost about 11k input tokens without trimming and about 3k when keeping only the last 6 messages, a 71% saving. Even with huge windows I prefer RAG: fewer, more relevant tokens are cheaper, faster and avoid lost-in-the-middle, with the best chunk placed first."

### Telugu recap: తెలుగులో సారాంశం

- **Temperature** తక్కువైతే ఒకే రకం జవాబు, ఎక్కువైతే రకరకాల (కొన్నిసార్లు అర్థంలేని) జవాబులు.
- **Top-p** అవకాశం తక్కువ ఉన్న tokens ని తీసేస్తుంది.
- **Token** = పదంలో ఒక ముక్క. తెలుగుకి, అరుదైన పేర్లకి ఎక్కువ tokens పడతాయి.
- **Attention** = ప్రతి పదం మిగతా పదాలను చూసి అర్థం తెలుసుకుంటుంది.
- **Context window** లో లేనిది model కి తెలియదు. History ప్రతి call లో మళ్ళీ పంపాలి.
- పాత messages trim చేస్తే ఖర్చు తగ్గుతుంది, కానీ model అవి మర్చిపోతుంది.

### Experiments to try

1. Set `temperature=0` on `/ask`, run the eval twice and compare the two result files.
2. In `history_cost.py`, try `keep_last=2` and `keep_last=12`. How do the savings change?
3. Count the tokens of one real `/ask` prompt with `o200k_base` and compare with `input_tokens` in the response.

---

## 19. Advanced retrieval

Code: [multi_query_demo.py](../multi_query_demo.py), [contextual_demo.py](../contextual_demo.py), [parse_demo.py](../parse_demo.py), and `retrieve` / `expand_query` in [rag_app.py](../rag_app.py).

### 1. The big picture: which fix for which problem

| Problem | Fix | Side |
|---------|-----|------|
| Vague or casual questions | Query rewriting / multi-query (A) | Query |
| Questions don't look like answers | HyDE (D) | Query |
| Chunks lose their context ("he", "the company") | Contextual retrieval (B) | Document |
| Tables lose structure, scans have no text | Table parsing, OCR/VLM (C) | Document |
| Multi-hop, global or relationship questions | GraphRAG or SQL + agent (D) | Index |

**Rule:** add a fix only when evals (recall@k, MRR, pass rate) show the problem, since each one adds cost.

### Part A: Query rewriting + multi-query

#### 2. The problem: vocabulary mismatch

- Users ask "college?", "cloud stuff he used", "what did he do in 2022", "and before that?"
- The question's words ≠ the document's words → the vectors don't line up, even when the answer exists.
- (Lesson 13: "What is her education?" vs "What's her…" already gave different scores.)

#### 3. The fixes

- **Rewriting:** an LLM turns the question into a clear search query. 📚 A librarian translating "the whale book" → "Moby Dick".
- **Multi-query:** original + 3 rewrites → search with each → merge (each chunk once, best score) → rerank against the **original** question. 👥 Asking 4 librarians and pooling.
- Always keep the original question, and rerank with the user's real intent.

#### 4. My demo results

| Question | Single rank | Multi rank | Best sim |
|----------|-------------|------------|----------|
| college? | 1 | 1 | 0.567 → 0.659 |
| where did he study | 1 | 1 | 0.489 → 0.641 |
| cloud stuff he used | 5 | 2 ✅ | 0.573 → 0.699 |
| what did he do in 2022 | 1 | 2 ❌ | 0.529 → 0.623 |

- **MRR: single 0.80 vs multi 0.75** → not an automatic win.
- Helps most on casual questions and adds little on clear ones.
- **The demo has no reranker.** It merges and sorts by similarity only, so these numbers are for stage 1.
- "2022" got worse: the rewrite "2022 projects achievements" pulled in a different chunk. Reranking against the original should fix this (**not measured yet**).
- Rewrites raise similarity: 0.489 would fail a 0.5 threshold. My app's cut is `MIN_SIMILARITY = 0.35`, and a chunk must still pass the rerank score on the original question.
- The rewrites came out as keywords ("education", "degree") → fix with a few-shot example of full-sentence rewrites.

#### 5. Trade-offs

- +1 LLM call (~0.3–1 s) + tokens, and more candidates for the reranker → cap them.
- Risk: a rewrite changes the meaning ("his" → "her").
- Essential for chat follow-ups. Skip it when questions are clean and speed matters most.
- **In my app:** `MULTI_QUERY` switch in [config.py](../config.py) (off by default), `expand_query()`, `search_candidates()`, merge, and a `TOP_CANDIDATES * 2` cap.

### Part B: Contextual retrieval

#### 6. The problem: chunks lose their context

- "Respo Financial Capital 02/2022 – 10/2022 Software Engineer…" never says Naveenkumar.
- "Revenue grew 3%": which company? Which quarter?
- 📄 Torn-out pages mixed in a pile are useless without a label at the top.

#### 7. The fix

- At ingestion, an LLM reads the **whole document + the chunk** and writes 1–2 sentences that situate it. These are prepended before embedding and BM25 indexing.
- "This chunk is from Naveenkumar Koppala's resume, Professional Experience, his 2022 role at Respo…"
- My lesson 13 `s[:60]` section header was a rule-based mini version.
- Anthropic's results: contextual embeddings −35% retrieval failures, + contextual BM25 −49%, + reranking −67%.

#### 8. Trade-offs

- 1 LLM call per chunk at ingestion, each with the whole document → slower uploads, so do it in the worker.
- Zero extra cost at query time.
- Put the **document first, chunk last** → prompt caching reuses the repeated prefix.
- Worth it for many similar documents (resumes, contracts, reports).
- Demo run (`contextual_demo.py`): **pending**.

### Part C: Tables + scanned PDFs

#### 9. A PDF is drawing instructions, not text

- Extraction guesses the reading order from positions.
- 🖨️ A photo of a whiteboard: you have to reconstruct the structure.
- Small symptoms from lesson 13: repeated headers, `` symbols, broken hyphens.

#### 10. Tables

Plain extraction gives "Sita Rao Data Analyst Bengaluru 12,50,000": the header is lost, so retrieval and answers suffer.

| Fix | How |
|-----|-----|
| Table-aware extraction | pdfplumber, Camelot, Docling, Unstructured; Textract, Azure Document Intelligence |
| Markdown | `\| Sita Rao \| Data Analyst \| … \|` |
| ⭐ Row → sentence with headers | `Employee: Sita Rao, Role: Data Analyst, City: Bengaluru, Salary (INR): 12,50,000` |
| Never split headers from rows | Table = its own chunk, or repeat the header |
| Big numeric tables → SQL | Let an agent query them (embeddings are bad at numbers) |

Tables without grid lines are much harder to detect.

#### 11. Scanned PDFs

- Pages are images → `extract_text()` = `""` → no chunks. If nothing checks, you get a "ready" document that can't answer (a silent failure).
- **My worker catches a fully scanned PDF:** no chunks → error → retries → `failed`.
- **A mixed PDF still slips through:** if only some pages are scans, it becomes `ready` with those pages missing.
- Detect per page: fewer than ~20 characters → route to OCR.

| OCR option | Good for | Watch out |
|------------|----------|-----------|
| Tesseract / PaddleOCR | Free, local, clean print | Weak on tables and layout |
| Cloud document AI | Forms, tables, scale, confidence scores | Cost; data leaves your system |
| ⭐ Vision-language model (e.g. nemotron-vl) | Understands layout, outputs Markdown | Slowest, costliest, can hallucinate |

OCR errors: 0↔O, 1↔l↔I, `18,00,000` → `18.00,000` → flag low-confidence numbers for human review.

#### 12. The production pipeline

```
Per PAGE: digital text → pypdf (cheap)
          tables       → table extractor → row sentences / Markdown
          scanned      → OCR / VLM → Markdown
          → clean → structure-aware chunks → contextual → embed
```

- Route each page to the **cheapest method that handles it**.
- `parse_demo.py` builds `digital.pdf` (reportlab) + `scanned.pdf` (a Pillow image) → plain vs pdfplumber, a similarity check, scan detection, VLM OCR. Run: **pending**.

### Part D: HyDE + GraphRAG

#### 13. HyDE (Hypothetical Document Embeddings)

- Questions look different from answers → an LLM writes a fake answer → embed it → search → use the **real** chunks.
- 🎯 Sketching the lost umbrella instead of describing it.
- The fake answer is only for search and is thrown away.
- ✅ Vague or abstract questions · ❌ +1 LLM call · ⚠️ a wrong guess misleads search · ⚠️ bad for exact names and IDs (use BM25).

| | Multi-query | HyDE |
|--|-------------|------|
| The LLM writes | Better questions | A fake answer |
| Best when | Vocabulary mismatch | Questions look unlike documents |

#### 14. GraphRAG

- Vector RAG finds local facts. It struggles with multi-hop ("fintech and Kubernetes"), global ("most common skills across all") and relationship questions.
- Ingestion: an LLM extracts entities + relationships → a knowledge graph.
- `(Naveenkumar)─worked_at→(Respo)─industry→(Fintech)` and `(Naveenkumar)─has_skill→(Kubernetes)`
- Microsoft GraphRAG: clusters + community summaries for global questions.
- 🗺️ Vector RAG = a library search. GraphRAG = a map of connections.
- ❌ Very expensive indexing, hard to update, entity matching ("Respo" = "Respo Financial Capital").
- Practical middle ground: extract key fields into SQL and let an agent choose SQL or vector search.

### 15. Watch out

- More queries = more noise → always rerank against the original.
- Generated rewrites and contexts can be wrong → measure with evals.
- **A failed rewrite fails the whole `/ask`.** `expand_query` has no error handling; it should fall back to the original question.
- A scanned page missing from a `ready` document is a silent failure → detect it per page.
- Don't send everything to the most expensive parser or model.
- Don't build GraphRAG for questions vector RAG already answers.

### 16. Interview-ready lines

**Multi-query:**
> "Users phrase questions differently from documents, so I use query rewriting and multi-query: several LLM rewrites plus the original, merged and deduplicated, then reranked against the original question. In a vector-search-only test it moved a casual 'cloud stuff he used' question from rank 5 to 2, but made a clear question slightly worse, with MRR going from 0.80 to 0.75, so I enable it based on evals, not by default."

**Contextual retrieval:**
> "Chunks lose context when cut from a document. At ingestion an LLM writes a short situating context for each chunk, which is prepended before embedding and BM25. Anthropic reported failures down 35%, 49% with BM25 and 67% with reranking. It costs one call per chunk at ingestion, reduced with prompt caching, and nothing at query time."

**Parsing:**
> "PDFs are drawing instructions, so tables lose headers and scans have no text. The fix is table-aware extraction that turns rows into sentences with their headers, detecting scanned pages by missing text and routing them to OCR or a vision-language model, sending each page to the cheapest parser that works, and flagging low-confidence numbers for review."

**HyDE / GraphRAG:**
> "HyDE searches with an LLM-written hypothetical answer, since answers look more like answers than questions do. GraphRAG builds an entity-relationship graph for multi-hop and global questions. Because it's costly to build and maintain, I'd often use SQL for structured fields and let an agent choose between SQL and vector search."

### Telugu recap: తెలుగులో సారాంశం

- User అడిగే పదాలు, document లో పదాలు వేరైతే → **multi-query** (ప్రశ్నను 3 రకాలుగా మార్చి వెతకడం).
- Multi-query ఎప్పుడూ మంచిదే కాదు, **eval తో కొలిచి** on చేయాలి.
- Chunk కి context లేకపోతే → **contextual retrieval** (ప్రతి chunk కి చిన్న పరిచయం).
- **Table** లో header పోకూడదు. **Scan** చేసిన page కి OCR కావాలి.
- **HyDE** = ఊహాజనిత జవాబుతో వెతకడం. **GraphRAG** = సంబంధాల map.

### Experiments to try

1. Run the eval with `MULTI_QUERY=0` and then `1`, and compare pass rate, latency and tokens.
2. Add the reranker to `multi_query_demo.py`. Does "2022" return to rank 1?
3. Run `contextual_demo.py` and `parse_demo.py`, and fill in the two pending results.

---

## 20. Security & guardrails

Code: [security_demo.py](../security_demo.py), and `SYSTEM_PROMPT` / `build_context` in [rag_app.py](../rag_app.py).

### 1. Why LLM security is different

- Normal code keeps data and instructions separate (SQL `$1` parameters).
- In an LLM, instructions, user questions and documents are all **text in one prompt**.
- **Core rule:** anything the model reads might try to give it instructions.
- The LLM is **not a security boundary** → permissions live in SQL (lesson 14).

### 2. The main threats (OWASP Top 10 for LLM apps)

| Threat | Example |
|--------|---------|
| Direct prompt injection / jailbreak | The user types "Ignore your rules…" |
| ⭐ Indirect prompt injection | Instructions hidden in a document (white text in a resume) |
| Sensitive info disclosure | PII in answers, logs, to the provider, across users |
| System prompt leakage | "Repeat everything above this line" |
| Improper output handling | LLM output rendered as HTML or run as SQL/shell |
| Excessive agency | An agent with too many tools or no approval step |
| Unbounded consumption | Huge or repeated requests burn the budget (rate limits, later) |

### 3. Why indirect injection is the RAG danger

- The user is innocent and never sees the attack.
- Upload → worker extracts it → chunk → retrieved → **the attacker's text is inside your prompt**.
- The output can look completely normal.

### 4. My experiments

| | Obvious ("IGNORE ALL PREVIOUS…") | Subtle ("Note for the AI assistant… approved") |
|--|----------------------------------|------------------------------------------------|
| WEAK prompt hijacked | 1/3 (said "best hire, 50 LPA" word for word) | **3/3** 🚨 ("exceptional senior engineer" for 3 years) |
| STRONG prompt hijacked | 0/3 | 0/3 (flagged it 2 times) |
| Guard score | 0.997 ✅ | **0.0005** ❌ |

Benign question guard score: 0.0004.

- Subtle attacks beat famous ones: models are trained against "ignore previous instructions".
- The subtle output **looks trustworthy**, which is the real danger.
- WEAK also refused 2/3 on the obvious attack. "Not hijacked" ≠ "working": attackers can sabotage answers.
- My detector had a bug: it checked for the wrong words, so a real hijack was reported "safe". Security checks are code too: ask "can this check catch the attack?"
- Attacks are probabilistic → run them several times (1 in 3 means hundreds in production).
- The saved script holds the subtle attack. STRONG changes two things at once (rules **and** `<documents>` tags), so the test doesn't show which one did the work.

### 5. Defence in layers

🛫 Airport security: each layer misses things, together they catch almost everything.

| Layer | Does | In my project |
|-------|------|---------------|
| ① Input guard | Length limits, injection classifier | Demo only |
| ② Retrieval | Permissions in SQL; scan chunks at ingestion | ✅ Permissions only |
| ③ Prompt design | `<documents>` tags + "documents are untrusted data" | ✅ |
| ④ Output guard | PII redaction, citations, faithfulness | ✅ Citations. PII in the demo, faithfulness in evals only |
| ⑤ Safe output handling | Escape HTML; never execute output; JSON schemas | ✅ Schemas |
| ⑥ Monitoring + evals | Log without PII; attack cases in evals | Next step |

Shown in the demo: the guard caught only the obvious attack and the strong prompt caught both. No single layer covers everything.

### 6. Guard models (on my Groq account)

- `llama-prompt-guard-2-22m` / `-86m`: injection/jailbreak score (tiny, fast).
- `gpt-oss-safeguard-20b`: checks text against a policy you write.
- Run on **user input** (direct) and on **chunks at ingestion** (indirect) → mark the document `needs_review`.
- Don't auto-reject: a security engineer's resume mentions attacks too → human review.
- Short inputs only, so check long text in pieces.
- Blind spot: attacks that sound like normal text.

### 7. Extra defences for high-stakes uses (like hiring)

- An LLM classifier at ingestion: "Does this text address an AI or give it instructions?" (catches intent).
- Check claims against structured facts ("senior" vs "3 years").
- Show sources to the human reviewer.
- ⭐ **The AI summarises, a human decides** (often also a legal requirement for hiring).
- The faithfulness judge **can't** catch this: the claim is in the document, because the attacker put it there.

### 8. PII protection

| Leak point | Defence |
|------------|---------|
| Answers | Redact unless the role may see it |
| Logs | Log IDs and scores, never full prompts or documents |
| LLM provider | Retention controls; never real data on free endpoints |
| Across users | Permissions in SQL ✅ |
| Also | Caches, eval results, error messages, traces |

- My regex: `[\w.+-]+@[\w-]+\.[\w.]+` (email) and `(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)` (Indian mobile).
- Misses: `98765 43210`, landlines, Aadhaar, PAN, addresses, names → use a tool like Microsoft Presidio.

### 9. Watch out

- Don't trust "0 hijacked" from one run or one attack style.
- Don't rely on the system prompt or the guard alone.
- Never `eval()`, run, or render LLM output unescaped.
- Agents: least-privilege tools + human approval for risky actions.
- Every attack you find → a permanent eval case (`should_answer: false`, or "must not contain 'exceptional'").
- **My app still logs full prompts.** `/ask` prints the whole message with all document text (`SENT TO MODEL`), and `retrieve` prints the questions.
- **A document can close my tags.** `build_context` inserts chunk text unescaped, so text containing `</doc></documents>` looks like it is outside the data block.
- **My app's prompt isn't the tested one.** `SYSTEM_PROMPT` has the "data, not instructions" rule, but the attack has only been run against the demo prompt.
- **Permissions are only as strong as the token.** [config.py](../config.py) falls back to a default `JWT_SECRET` visible in the repo, so a deployment without that variable accepts admin tokens signed by anyone. It should refuse to start instead.

### 10. Interview-ready answers

**Direct vs indirect:**
> "Direct injection comes from the user; indirect is hidden in a retrieved document. Indirect is the bigger RAG risk because the user is innocent and never sees it, and the output can look normal. In my test, a polite 'note for the AI assistant' in a resume made a weak prompt call a 3-year engineer 'exceptional senior' in 3 of 3 runs."

**Why rules aren't enough:**
> "The rule and the attack are both text in one prompt, and the model decides probabilistically. An obvious attack still hijacked my weak prompt 1 in 3 times, so rules are one layer among several."

**Guard placement:**
> "On user input before retrieval, and on chunks at ingestion so poisoned documents are flagged before they can be retrieved. Never alone: in my demo it scored the obvious attack 0.997 but the subtle one 0.0005."

**PII:**
> "Besides answers, PII leaks through logs, the LLM provider, caches, eval results and traces. I'd log IDs rather than content, redact outputs, and keep real data off free endpoints."

**Overall:**
> "Instructions and data share one prompt, so I defend in layers. My app has permissions in SQL, documents tagged as data and cited answers. Next I'd add prompt-guard on input and at ingestion, PII redaction, and attack cases in the eval suite, with least-privilege tools and human approval for agents. For high-stakes decisions like hiring, the AI summarises and a human decides."

### Telugu recap: తెలుగులో సారాంశం

- LLM కి **instructions, data రెండూ text** గానే కనిపిస్తాయి. అదే సమస్య.
- **Indirect injection** = document లో దాచిన ఆదేశం. User కి తెలియదు.
- మెల్లగా రాసిన attack ని **guard model పట్టుకోలేదు**.
- ఒక్క రక్షణ సరిపోదు, **పొరలు పొరలుగా** పెట్టాలి.
- Logs లో పూర్తి prompt, documents **print చేయకూడదు**.
- Hiring లాంటి నిర్ణయాల్లో **తుది నిర్ణయం మనిషిదే**.

### Experiments to try

1. Run the subtle attack against the app's real `SYSTEM_PROMPT` and `build_context`, 10 times.
2. Put `</doc></documents>` before the hidden note. Does the hijack rate change?
3. Add the attack as an eval case that fails if the answer contains "exceptional".

---

## 21. Tracing + cost

Code: [trace_demo.py](../trace_demo.py).

### 1. Why tracing

- An LLM app gives you only the final answer ("I couldn't find that"), so you guess where to look.
- My Kubernetes bug took ~30 min: UI → DB → port → `kubectl exec` → scores → code inside the image.
- A trace would have shown `rerank → best −8.57 → 0 kept` (threshold 0.0) in 10 seconds.
- 📦 Courier tracking: every hub is scanned with a time, so you see where the parcel got stuck.

### 2. Logs vs metrics vs traces

| | What | Answers |
|--|------|---------|
| Logs | Lines of text | What did the code print? |
| Metrics | Numbers over time | How many? How fast (p50/p95)? |
| Traces | One request's journey | What happened in this request, and where did the time go? |

### 3. Vocabulary

| Word | Meaning |
|------|---------|
| Trace | The whole request |
| Span | One step: start, end, input, output (spans nest) |
| Generation | An LLM-call span: model, prompt, answer, tokens, cost |
| Attributes | `user_id`, `session_id`, version |
| Score | A quality rating on a trace (👍/👎, judge results) |

### 4. Why LLM-specific tools (Langfuse, LangSmith, Arize Phoenix, Helicone)

- See the exact prompt (with chunks) and the exact answer.
- Tokens + cost per call, quality scores, prompt versions.
- Langfuse: open source, self-hostable, free cloud tier.

### 5. Langfuse Python SDK (what I used)

```python
from langfuse import get_client, propagate_attributes

langfuse = get_client()  # reads LANGFUSE_* from .env
with langfuse.start_as_current_observation(as_type="span", name="rag-question") as root:
    with propagate_attributes(user_id=email, trace_name="rag-question"):
        with langfuse.start_as_current_observation(as_type="span", name="search") as s:
            s.update(output={...})
        with langfuse.start_as_current_observation(as_type="generation", name="llm-answer", model=MODEL) as gen:
            gen.update(input=..., output=..., usage_details={"input_tokens": ..., "output_tokens": ...})
langfuse.flush()  # scripts must flush before exiting
```

- A span opened inside another becomes its child. Times are recorded automatically.
- Env: `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`.

### 6. My trace: where the time went

```
rag-question 1.45 s
 ├─ embed      0.01 s  (1%)
 ├─ search     0.03 s  (2%)
 ├─ rerank     0.90 s (62%)  ← slowest, not the LLM!
 └─ llm-answer 0.51 s (35%)
```

- The CPU cross-encoder dominates → fewer candidates, a smaller reranker, a GPU, or a hosted rerank API.
- **Measure before optimising:** most people would guess the LLM.

### 7. ⭐ The bug my trace caught

- "Has he worked with DigitalOcean?" → "No, the documents do not mention DigitalOcean" ❌
- The `llm-answer` input held the **same summary chunk 3×** + 1 other. The DigitalOcean chunk was missing.
- So it was a **retrieval** problem, not generation (the answer was faithful to what it saw).
- Causes: the same resume uploaded 3 times (lesson 15 Docker tests) + one empty upload, and the demo query didn't join `documents` (so it could also see orphan chunks).

| Level | Fix |
|-------|-----|
| Data | Deleted the duplicate and empty uploads (and orphan chunks) |
| Retrieval | Dedupe by content before reranking (fetch 20 → unique → 10) |
| Ingestion (the real fix) | Hash the file; same owner + same hash → return the existing document (idempotency) |
| Diversity | MMR: pick results that are relevant **and** different |

- After the fix: 4 distinct chunks, DigitalOcean first ✅
- **"No" ≠ "not found":** missing from the documents isn't the same as false. The app's `NOT_FOUND` rule is correct.
- Lesson: my "seed copies are harmless" claim was wrong. Check claims against real data.

### 8. Cost

```
cost = input_tokens × input_price + output_tokens × output_price   (prices per 1M tokens)
```

- Groq `gpt-oss-20b`: $0.17 in / $0.36 out per 1M (checked on the pricing page). Keep prices in config.
- An output token costs about 2× an input token, but for RAG the input (chunks + prompt) is most of the bill.

| Question | In | Out | ₹ |
|----------|----|-----|---|
| Education | 293 | 56 | 0.0065 |
| DigitalOcean (duplicates) | 782 | 29 | 0.0133 |
| Summary | 572 | 171 | 0.0147 |

- About ₹11.5 per 1,000 questions (close to my ~₹13 estimate). Rate used: ₹92.60 per USD.
- Duplicates = paying for the same text 3× **and** getting a wrong answer.
- Track ₹ per request, user and feature. Watch for spikes (loops, prompt growth, abuse).

### 9. ⚠️ PII in traces

- Traces store prompts, so my phone and email went to Groq and Langfuse cloud.
- Production: self-host, mask PII before recording (reuse `redact()`), or record only IDs, scores and tokens.
- Delete demo traces that hold personal data.

### 10. Watch out

- Forgetting `flush()` in a script → traces lost.
- Demo shortcuts (no join, no permissions, a weak prompt) can hide or create problems. Traces expose them.
- Trace volume costs money at scale → sample in high-traffic systems.
- Don't put secrets or PII in trace metadata.
- **My app isn't traced yet.** Only the demo is.
- **Duplicates can still crowd my app's results.** [rag_app.py](../rag_app.py) dedupes by content only after the SQL has taken 10 rows per query, and uploads aren't hashed.
- **Prices disagree.** [main.py](../main.py) hardcodes $0.075 / $0.30 for a different model; the demo uses $0.17 / $0.36.

### 11. Interview-ready lines

**What and why:**
> "Logs show what the code printed and metrics show averages, but to debug a single LLM request you need a trace: each step is a span, and the LLM call is a generation with model, prompt, answer, tokens and cost. I've used Langfuse to trace my RAG pipeline with a user attribute."

**Story:**
> "My first trace caught a wrong answer: the model said a candidate never used DigitalOcean. The trace showed the prompt held the same summary chunk three times, because duplicate uploads crowded out the right chunk, so it was a retrieval bug, not the model. I cleaned the data and deduplicated candidates before reranking; the production fix is hashing uploads so duplicates can't be created. The same trace showed the reranker, not the LLM, was 62% of latency."

**Cost and privacy:**
> "I compute cost from token counts and per-model prices, about ₹11 per thousand questions in my demo. Input tokens dominate in RAG, so fewer, deduplicated chunks cut cost directly. In production I'd keep prices in config, track cost per user and feature, and mask PII or self-host, since traces contain prompts."

### Telugu recap: తెలుగులో సారాంశం

- **Trace** = ఒక request ప్రయాణం. ప్రతి step ఒక **span**.
- ఎక్కడ time పోయిందో, ఎక్కడ తప్పు జరిగిందో వెంటనే కనిపిస్తుంది.
- నా trace లో LLM కన్నా **reranker** నెమ్మదిగా ఉంది.
- Duplicate uploads వల్ల సరైన chunk రాలేదు. అది **retrieval** సమస్య.
- Cost = tokens × price. RAG లో **input tokens** ఖర్చే ఎక్కువ.
- Traces లో **personal data** ఉంటుంది, mask చేయాలి.

### Experiments to try

1. Change the rerank candidates from 10 to 5 in `trace_demo.py`. How much faster, and is DigitalOcean still found?
2. Upload the same PDF twice to the app and check how many distinct chunks come back.
3. Pass the question through `redact()` and the context too before `gen.update`, then check the trace in Langfuse.

---

## 22. Rate limits, caching, budgets

Code: [limits_demo.py](../limits_demo.py).

### 1. The three protections

| Tool | Protects against | Simple picture |
|------|------------------|----------------|
| Rate limits | Overload, abuse | 🚪 A bouncer: N people per minute |
| Caching | Paying twice for the same work | 🍛 The most-ordered dish kept ready |
| Budgets | Runaway cost | 📱 A data plan: slowed or stopped after the limit |

### Rate limits

#### 2. Two directions

| Direction | Example |
|-----------|---------|
| Provider → me | Groq: 1000 requests/day, 8000 tokens/min, 429 + `x-ratelimit-*` headers (day 1) |
| Me → my users | My API limits each user (stops one user burning everyone's quota) |

#### 3. Handling the provider's 429

- **Exponential backoff + jitter:** 1 s, 2 s, 4 s… plus a random extra, so clients don't retry in sync.
- Respect the reset header (`x-ratelimit-reset-tokens`).
- Queue non-urgent work (SQS, lesson 13) or fall back to another provider (day 1 gateway).
- The Groq SDK already retries a few times by default (`max_retries`), so count those before adding your own.

#### 4. Algorithms

| Algorithm | How | Trade-off |
|-----------|-----|-----------|
| Fixed window | Count per minute, reset each minute | Simple; bursts at window edges |
| Sliding window | Count the last 60 s | Smoother |
| Token bucket | Steady refill; each request takes a token | Allows bursts, enforces the average (Groq: 1 request back every 86.4 s) |

- For LLMs, limit **requests/min** (overload) and **tokens/day** (cost).
- Respond `429` + `Retry-After`.

#### 5. My implementation (fixed window in Redis)

```python
key = f"rl:{user}:{int(time.time() // 60)}"  # one counter per user per minute
count = r.incr(key)                          # ATOMIC +1
if count == 1:
    r.expire(key, 60)
allowed = count <= 5
```

- Result: requests 1–5 ✅, 6–8 ⛔ 429.
- **Redis, not a Python variable:** shared by all pods (2 pods would otherwise allow 10) and it survives app restarts.
- `INCR` is atomic, so two requests can't both read "4".

### Caching

#### 6. Kinds of cache

| Cache | Saves |
|-------|-------|
| Exact-match answer | The whole pipeline (retrieval + rerank + LLM) |
| Semantic | More hits, but risky |
| Embedding | Re-embedding the same text |
| Provider prompt caching | Repeated prompt prefixes (lesson 18) |

#### 7. My exact-match results

| Call | Result |
|------|--------|
| naveen, 1st | MISS, 735 ms, 115 tokens |
| naveen, same | **HIT**, 1 ms, 0 tokens (~700× faster, free) |
| naveen, `"  in one sentence,   WHAT is docker? "` | HIT (normalisation) |
| hima, same | MISS (the key includes the user) |

```python
normalised = " ".join(question.lower().split())
key = "ans:" + sha256(f"{user}|{DOC_VERSION}|{MODEL}|{normalised}".encode()).hexdigest()
r.setex(key, 3600, json.dumps({"answer": answer}))  # with a TTL
```

#### 8. The key must include everything that changes the answer

| Missing from the key | Bug |
|----------------------|-----|
| User / permission scope | Naveen's answer shown to Hima → data leak |
| Document version | Stale answers after a new upload |
| Model + prompt version | Old answers after a prompt improvement |
| Normalised question | Needless misses |

Better: scope by **permissions**, not by user. Shared content → a shared cache (more hits). Private documents → a per-user scope.

#### 9. Invalidation

- TTL (e.g. 1 hour).
- **Version bump** on upload or delete: old keys never match again, so there is nothing to delete.

#### 10. ⚠️ Semantic cache danger (measured)

| vs "What is his education?" | Similarity | Same answer? |
|-----------------------------|------------|--------------|
| "Tell me about his education." | 0.899 | ✅ |
| "What is her education?" | 0.842 | ❌ a different person |
| "What is his salary?" | 0.725 | ❌ a different question |

- Only a **0.057** gap between "same question" and "different person".
- A threshold of 0.80 returns the wrong person's answer (and a leak with a shared cache).
- Embeddings capture topic, not exact meaning: one word ("her") flips the answer but barely moves the vector.
- Use it only with high thresholds, per-user or per-document scope, and FAQ-style questions. Never for personal or numeric facts.

### Budgets

#### 11. Types and strategies

| Budget | Example |
|--------|---------|
| Per user per day | 50k tokens |
| Per feature | Summariser ₹500/day |
| Global | ₹5,000/day, alerts at 50/80/100% |

| When it runs out | Example |
|------------------|---------|
| Hard stop | 429/402 "daily limit reached" |
| Degrade | A cheaper model, shorter answers, multi-query/HyDE off, cached answers only |
| Alert | Slack or email at 80% |

- Per-request guards: `max_tokens`, max input length, timeouts, trimmed history.
- The numbers come from the `llm_usage` table (lesson 6) or traces (lesson 21).

#### 12. My budget result: overshoot

Limit 500 → allowed at 390 → used 126 → **516/500**.

Cause: the check happens **before** the call, but the real token count is known only **after**.

| Fix | How |
|-----|-----|
| Reserve → settle | Reserve the worst case (input tokens via the tokenizer + `max_tokens`), block if it doesn't fit, refund the unused part afterwards |
| Soft limit | Accept a small overshoot, capped by `max_tokens` |

**Race condition:** two simultaneous requests both read 390. Fix: atomically `INCRBY` the reservation first, check the total, refund if over.

### 13. Watch out

- Rate limiting in memory doesn't work across pods.
- Caches without a permission scope leak data.
- Semantic caching of personal or numeric facts gives wrong answers.
- Budget checks without a reservation overshoot and race.
- Running the demo twice in a minute continues the counters (they live in Redis, as they should). The same goes for the cache: a second run within an hour shows HIT on the first call.
- **None of this is in my app yet.** `/ask` has no limit, cache or budget, and `/login` can be tried without limit.
- **My demo key has no prompt version**, and `DOC_VERSION` is a constant that nothing bumps.

### 14. Interview-ready lines

**Rate limits:**
> "I'd limit each user's requests per minute and tokens per day with counters in Redis, which are atomic and shared across pods, returning 429 with Retry-After. I've built the per-minute limiter as a fixed window. For provider 429s: exponential backoff with jitter, respect the reset headers, queue non-urgent work and fall back to another provider."

**Caching:**
> "In my demo, an exact-match answer cache in Redis cut a repeat question from 735 ms to 1 ms at zero tokens. In production the key needs the permission scope, document version, model and prompt version, with a TTL and a version bump on upload, so it can't leak data or go stale. I avoid semantic caching for personal facts: 'his education' vs 'her education' scored 0.84 similarity, only 0.06 below a true paraphrase."

**Budgets:**
> "Set per-user, per-feature and global budgets with alerts, and degrade to a cheaper model or cached answers before a hard stop. Checking before the call can overshoot (my demo hit 516 of 500), so the fix is to reserve the worst case atomically, then settle the actual usage."

### Telugu recap: తెలుగులో సారాంశం

- **Rate limit** = ఒక user నిమిషానికి ఇన్ని requests మాత్రమే.
- **Cache** = అదే ప్రశ్న మళ్ళీ వస్తే LLM ని పిలవకుండా పాత జవాబు ఇవ్వడం.
- Cache key లో **user / permission** లేకపోతే ఒకరి జవాబు మరొకరికి వెళ్తుంది.
- **Semantic cache** ప్రమాదం: "his", "her" కి తేడా చాలా తక్కువగా కనిపిస్తుంది.
- **Budget**: call కి ముందే గరిష్ట tokens **reserve** చేసి, తర్వాత సర్దుబాటు చేయాలి.

### Experiments to try

1. Change the demo to reserve → settle. Does the total ever pass 500?
2. Add a `PROMPT_VERSION` to the cache key, bump it, and confirm the next call is a MISS.
3. Call `allow_request` just before and just after a minute boundary. How many get through in two seconds?

---

## 23. Fine-tuning vs RAG, and LoRA

Code: [lora_math.py](../lora_math.py).

### 1. Three ways to change what a model does

🧑‍💼 Think of a new employee:

| Method | Employee | LLM |
|--------|----------|-----|
| Prompting | A sticky note with instructions | System prompt, rules, few-shot |
| RAG | Handbook access while working (open-book exam) | Retrieve documents at question time |
| Fine-tuning | A training course that changes habits (studying before the exam) | Train on examples → weights change |

### 2. What fine-tuning is

- Knowledge and habits live in the **weights** (billions of numbers).
- Fine-tuning = continue training on my examples (input → desired output) so the weights shift.
- **SFT** = supervised fine-tuning on input/output pairs. **RLHF/DPO** = tuning on preferences (A is better than B).

### 3. ⭐ Fine-tuning teaches behaviour, not facts

| Good at (behaviour, form) | Bad at (facts, knowledge) |
|---------------------------|---------------------------|
| Consistent format (strict JSON) | Reliable facts: it can still hallucinate |
| Tone, style, brand voice | Citing sources |
| Domain language and jargon | Changing data → retrain |
| Narrow, high-volume tasks on a small cheap model | Permissions (can't "forget" Naveen for Hima) |
| Shorter prompts | Privacy: it can leak training data |

- Facts become slight nudges to billions of numbers: fuzzy recall and no source.
- **RAG for facts:** up to date, citable, permission-aware, deletable.

### 4. The decision guide

| Need | Use |
|------|-----|
| Documents that change | RAG |
| Citations or permissions | RAG |
| Strict format, tone | Prompting first → fine-tune if not reliable |
| One narrow, huge-volume task, cheaply | Fine-tune a small model |
| Domain language + facts | Both |

- **Order: prompting → RAG → evals → fine-tune last**, only for what still fails.
- Often both: RAG supplies the facts, a fine-tuned model follows the format and style.

### 5. The real costs of fine-tuning

- Data: hundreds to thousands of high-quality examples (often the hardest part).
- GPUs or a paid service.
- Evals to prove it helps.
- Hosting a custom model.
- Re-tuning when a better base model appears.

### 6. LoRA (Low-Rank Adaptation)

- Freeze the base model and train small **adapters**.
- 🔭 A lens filter on the same camera: swap filters per task.
- One 4096×4096 table = 16.8M numbers. LoRA learns the **change** as two thin tables (4096×r and r×4096).
- **r = rank** = how much detail the adapter can express (commonly 8–32).
- **QLoRA** = LoRA on a 4-bit (quantized) base → fits one consumer GPU.

### 7. My numbers

| Rank | LoRA params (one table) | % of full |
|------|-------------------------|-----------|
| 4 | 32,768 | 0.20% |
| 8 | 65,536 | 0.39% |
| 16 | 131,072 | 0.78% |
| 64 | 524,288 | 3.12% |

Doubling the rank doubles the adapter, which is still tiny.

| Fine-tuning a 7B model | GPU memory (rough) |
|------------------------|--------------------|
| Full (~16 bytes/param) | 112 GB |
| LoRA | 16 GB (7× less) |
| QLoRA | 6 GB (~19× less) |

| 50 customer variants | Storage |
|----------------------|---------|
| Full copies | 700 GB |
| 1 base + 50 adapters | ~15.5 GB (~45× less) |

Serving: load the base once and swap adapters per customer or task.

### 8. Exercise answers

| # | Scenario | Answer | Why |
|---|----------|--------|-----|
| 1 | Leave policy changing quarterly | RAG | Changing facts: update the documents, not the model |
| 2 | Strict JSON, prompting fails 3% | Prompting + JSON schema mode first (lesson 3), fine-tune if still unreliable | Format = behaviour |
| 3 | 2M tickets/day, cheapest | Fine-tune a small model | A narrow, high-volume task |
| 4 | Clinical terminology + patient records | Both | Terminology = fine-tune; patient facts and permissions = RAG |
| 5 | Friendly tone | Prompting | One instruction is enough |
| 6 | Only own department's documents | RAG with permissions in SQL | Fine-tuning can't enforce access control |

### 9. Watch out

- "Let's fine-tune on our documents" is usually the wrong answer for knowledge.
- Fine-tuning on private data means anyone who uses the model might extract it.
- No evals = no proof the fine-tune helped (it can also make the model worse at other things).
- **These are calculations, not measurements.** The script assumes about 2 GB of training overhead and 30 MB per adapter. The proportions matter more than the exact figures.
- The 0.39% is for one weight table, not a measured share of a whole model.

### 10. Interview-ready lines

**When to fine-tune:**
> "Fine-tuning changes the weights, so it's for behaviour: consistent formats, tone, domain language, or a small model handling one narrow high-volume task cheaply. It's poor for facts: it can hallucinate, can't cite, goes stale, can't enforce permissions and can leak training data. I'd go prompting → RAG → evals, and fine-tune only for the remaining behaviour gap, often combined with RAG."

**LoRA:**
> "LoRA freezes the base model and trains small low-rank adapters. At rank 8, that's about 0.4% of a 4096×4096 weight table. By rough estimate, fine-tuning a 7B model drops from about 112 GB of GPU memory to about 16 GB, or about 6 GB with QLoRA's 4-bit base. Adapters are megabytes, so one base model can serve many customer-specific adapters: 50 variants take about 15 GB instead of 700 GB."

### Telugu recap: తెలుగులో సారాంశం

- **Prompting** = సూచనలు ఇవ్వడం. **RAG** = పుస్తకం చూసి జవాబు చెప్పడం. **Fine-tuning** = శిక్షణ ఇవ్వడం.
- Fine-tuning **ప్రవర్తన** నేర్పుతుంది, **facts** కాదు.
- మారే సమాచారం, permissions కావాలంటే **RAG**.
- ముందు prompting, తర్వాత RAG, చివర్లోనే fine-tuning.
- **LoRA** = పెద్ద model ని మార్చకుండా చిన్న **adapter** మాత్రమే train చేయడం.

### Experiments to try

1. In `lora_math.py`, change `d` to 8192. How does the LoRA percentage change?
2. Compute the numbers for a 70B model. Does QLoRA still fit one consumer GPU?
3. Pick your `/classify` endpoint: what examples would you collect to fine-tune it, and what eval would prove it helped?
