# Phase 4 Notes: Production Quality

Revision notes for interviews. Examples come from my own code: [evals/run_eval.py](../evals/run_eval.py) and the cases in [evals/](../evals/).

## Summary

| # | Lesson | Key idea | Status |
|---|--------|----------|--------|
| 16 | Evals | A fixed set of test questions with expected answers, scored automatically | 🟡 In progress |
| 17 | LLM-as-judge + evals in CI | Grade meaning with an LLM; fail the build if the score drops | ⬜ |
| 18 | Security | Prompt injection and data leaks | ⬜ |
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
