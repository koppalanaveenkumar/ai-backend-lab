# Phase 4 Notes: Production Quality

Revision notes for interviews. Examples come from my own code: [evals/run_eval.py](../evals/run_eval.py) and the cases in [evals/](../evals/).

## Summary

| # | Lesson | Key idea | Status |
|---|--------|----------|--------|
| 16 | Evals | A fixed set of test questions with expected answers, scored automatically | ✅ Done |
| 17 | LLM-as-judge + evals in CI | Grade meaning with an LLM; fail the build if a case fails | 🟡 recall@k / MRR run pending |
| 18 | LLM basics | Temperature, top-p, tokens, attention, context window | ✅ Done |
| — | Security | Prompt injection and data leaks (listed as 18 in [ROADMAP.md](../ROADMAP.md)) | ⬜ |
| 19 | Tracing + cost dashboards | Langfuse | ⬜ |
| 20 | Rate limits, caching, budget caps | Keep it affordable | ⬜ |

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
- **My app doesn't set temperature yet.** `/ask` in [rag_app.py](../rag_app.py) and the calls in [main.py](../main.py) run at the default. Only [judge.py](../evals/judge.py) sets `temperature=0`.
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
