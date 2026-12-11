# Phase 5 Notes: Agents

## Summary

| # | Lesson | Main idea | Status |
|---|---|---|---|
| 24 | Agent loop + agentic RAG | The LLM picks the steps; my code runs the tools | ✅ Done (demo) |
| 25 | LangGraph, multi-agent, CrewAI | A graph with saved state; a human approves risky actions | ✅ Done (demo; multi-agent and CrewAI are concept only) |

---

## 24. The agent loop + agentic RAG

Code: [agent_rag.py](../agent_rag.py)

### 1. Pipeline (workflow) vs agent

| | Pipeline / workflow | Agent |
|---|---|---|
| Who decides the steps | My code | The LLM |
| LLM calls | Fixed (usually 1) | Varies |
| Cost / latency | Predictable, low | Variable, higher |
| New kinds of questions | Only what I designed | Adapts |
| Debugging | Easy | Harder → traces essential |

- 🍳 A pipeline = a cook following a fixed recipe. An agent = a chef deciding from the fridge, tasting, adjusting.
- My RAG app is a pipeline: embed → search → rerank → LLM, in the same order every time.
- Use the simplest thing that works: an agent only when the steps can't be known in advance.
- My Lesson 4 `/agent` (weather, orders, exchange rate + max steps) was already a small agent.

### 2. The agent loop

```
THINK (read everything so far) → ACT (request a tool call) → OBSERVE (my code runs it, adds the result)
→ REPEAT … until an answer with no tool call
STOP: final answer · max steps · token budget · timeout
```

| Part | Mine |
|---|---|
| Model | gpt-oss-20b on Groq |
| Tools | Name + description + JSON schema: `search_documents`, `months_between` |
| State | The growing messages list |
| Stop conditions | `MAX_STEPS = 6` |
| Guardrails | Least-privilege tools, human approval (Lesson 20) |

- **Tool descriptions are prompts:** the model chooses from the name, description and schema.
- **The model never runs anything:** it requests a call; my code decides and runs it.

### 3. Agentic RAG

| Fixed RAG | Agentic RAG |
|---|---|
| Always searches (even "Hi!") | Decides whether to search |
| Searches with the user's words | Writes its own query (built-in rewriting) |
| Once | Searches again if results are thin |
| One source | Chooses tools: docs, SQL, calculator, APIs |
| No multi-step | Multi-hop + decomposition |

### 4. My results

| Question | Decision | Calls | Tokens |
|---|---|---|---|
| "Hi!" | No tool | 1 | 355 |
| Education | 1 search, query `'education'` | 2 | 824 |
| Anukta months + cloud | search → `months_between('10/2022','01/2025')` = 27 ✅ | 3 | 1,844 |
| 2022 vs current company | 2 searches (Respo, then Transnational AI) | 3 | 2,085 |

- Skipped search for a greeting ✅
- Used a tool for maths instead of mental arithmetic (numbers are split into tokens, Lesson 18) ✅
- Query decomposition ✅

### 5. ⚠️ Confident but incomplete

- Anukta → "used Google Cloud", but the chunk it saw also says DigitalOcean.
- The question said "which platform" (singular), so it picked one.
- Right steps, incomplete answer, full confidence: a typical agent failure.
- **Fixes:** prompt "If several items match, list all of them"; evals on final answers **and** tool calls.
- **Tool-design risk:** truncating results (`[:600]`) saves tokens but can hide facts.

### 6. The cost of being an agent

- Fixed RAG ≈ 470 tokens/question. Agent multi-hop ≈ 1,844–2,085 (~4×).
- Each loop resends the whole history, including tool results (the API is stateless, Lesson 18).
- → **Route:** simple questions to the cheap pipeline, multi-step ones to the agent. A small model can make the routing decision.

### 7. Risks and mitigations

| Risk | Mitigation |
|---|---|
| More calls → latency/tokens | Max steps, budgets (Lesson 22), routing |
| Loops | `MAX_STEPS`, clear stop instructions |
| Unpredictable | Evals on answers and tool calls (Lesson 17) |
| Hard to debug | Traces: every step a span (Lesson 21) |
| Harmful actions | Read-only tools; human approval for emails, deletes, payments |
| Permissions | Enforced **inside the tool** from the JWT user, never from model arguments or the prompt (Lesson 14) |

### 8. Implementation essentials

```python
resp = await llm.chat.completions.create(model=MODEL, messages=messages,
                                         tools=TOOLS, tool_choice="auto", ...)
msg = resp.choices[0].message
if not msg.tool_calls: return msg.content                 # final answer
messages.append({"role": "assistant", "content": msg.content or "",
                 "tool_calls": [tc.model_dump() for tc in msg.tool_calls]})
for tc in msg.tool_calls:
    args = json.loads(tc.function.arguments or "{}")
    result = run_tool(tc.function.name, args)             # MY code
    messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
```

Tools still join documents and dedupe (Lesson 21).

### 9. Quiz answers

- **Pipeline vs agent:** in a pipeline my code fixes the steps (cheap, predictable); in an agent the LLM picks them (flexible, costlier). Pipeline for known flows and simple questions; agent for multi-step questions whose steps vary.
- **Stop conditions:** a final answer (done), max steps (prevents infinite loops), a token budget (caps cost), a timeout (the user isn't kept waiting).
- **Why `months_between`:** LLMs are unreliable at arithmetic; a tool is exact, testable and cheaper.
- **Permissions:** inside the search tool, using the authenticated user from the JWT. The model and the prompt can be manipulated (injection, Lesson 20); code checks can't be talked out of it.

### 10. Watch out

- **The demo's search tool has no permission check.** It filters only on `status = 'ready'`, so it searches every user's documents, private ones too. [rag_app.py](../rag_app.py) has the filter (`owner_id` / `shared` / `admin`); `agent_rag.py` doesn't. Fine for a local script, a data leak in an API.
- **Only one stop condition is coded:** `MAX_STEPS`. Tokens are counted but never limited, and there's no timeout of my own.
- **A bad tool argument crashes the run.** `months_between('2022-10', …)` raises `ValueError`; so does malformed JSON. Better: return the error text as the tool result so the model can retry.
- **27 months doesn't count the end month.** Oct 2022 to Jan 2025 inclusive is 28. Decide which one the tool means and say so in its description.
- **No router and no agent evals yet.** Both are plans, not features.
- **~4× compares different questions.** To measure it properly, run the same question through both.

### 11. Interview-ready lines

- "An agent is an LLM in a loop: it requests tools, my code runs them, results go back, until it answers or hits a stop condition like max steps, a token budget or a timeout."
- "In agentic RAG, search is a tool. In my demo the agent skipped search for a greeting, wrote its own queries, split a comparison into two searches, and called a date tool to get 27 months instead of doing arithmetic."
- "It also gave a confident but incomplete answer, naming Google Cloud but not DigitalOcean, which is why I'd evaluate both answers and tool calls."
- "Multi-hop questions cost about four times the tokens of fixed RAG because history is resent each step, so I'd route simple questions to a fixed pipeline."
- "Tools should be least-privilege, risky actions need human approval, and permissions must be enforced inside the tools from the authenticated user, never by the model."

### Telugu recap: తెలుగులో సారాంశం

- **Pipeline** లో steps నా code నిర్ణయిస్తుంది. **Agent** లో LLM నిర్ణయిస్తుంది.
- Agent loop: ఆలోచించు → tool అడుగు → ఫలితం చూడు → answer వచ్చే వరకు మళ్ళీ.
- Model ఏదీ స్వయంగా run చేయదు. అది అడుగుతుంది, నా code run చేస్తుంది.
- Agent కి ఖర్చు ఎక్కువ (~4×). సులభమైన ప్రశ్నలకు pipeline చాలు.
- Permissions check tool లోపలే ఉండాలి, prompt లో కాదు.

### Experiments to try

1. Add "If several items match, list all of them" to `SYSTEM`, ask the Anukta question again, and see if DigitalOcean appears.
2. Set `MAX_STEPS = 1` and run the four questions. Which ones still get an answer?
3. Give `search_documents` a `user` argument from your code (not from the model) and add the same permission condition as `rag_app.py`. Check that one user can't find another's private file.

---

## 25. LangGraph, multi-agent, CrewAI vs LangGraph

Code: [agent_graph.py](../agent_graph.py)

### 1. Why a framework

| Need | Hand-written loop (Lesson 24) |
|---|---|
| Branching (email → ask a human first) | Messy if/else |
| Pause and resume (approval minutes or days later) | The loop must stay running |
| Save progress (crash at step 5) | Build it yourself |
| Several agents | Messy |
| See the flow | Read the code |

LangGraph organises my LLM code as a graph. I still call Groq myself.

### 2. LangGraph vocabulary

🚇 A metro map: stations = nodes, tracks = edges, signals = conditional edges, the ticket = state.

| Word | Mine |
|---|---|
| State | `messages` (+ `approved`) |
| Node | `agent`, `approval`, `tools` |
| Edge | `tools → agent` (makes the loop) |
| Conditional edge | `route_after_agent` → END / tools / approval |
| Checkpointer | `InMemorySaver` (Postgres/Redis in production): saves state after every step per `thread_id` |

- **Reducer:** `Annotated[list, operator.add]` appends new messages. No reducer (`approved`) overwrites.
- **`recursion_limit`** = LangGraph's max steps.

### 3. My graph

```
START → agent ─(no tool calls)──────────────▶ END
          ├─(normal tool)──▶ tools ──▶ agent
          └─(send_email)───▶ approval ⏸️ ──▶ tools ──▶ agent
```

| Old `run_agent()` | Graph |
|---|---|
| `for step in range(MAX_STEPS)` | `tools → agent` edge + `recursion_limit` |
| The LLM call | `agent_node` |
| `if not msg.tool_calls: return` | `route_after_agent` → END |
| Running the tools | `tools_node` |
| — | `approval_node` (new) |

Built by changing my Lesson 24 code, not rewriting it.

### 4. ⭐ Human-in-the-loop

- `interrupt(payload)` inside a node → the graph pauses and the state is saved.
- `ainvoke` returns `result["__interrupt__"]` → show the payload to the human.
- Resume: `ainvoke(Command(resume="yes"), config)` with the **same** `thread_id`.
- ⚠️ On resume, the node re-runs from its top → no side effects before `interrupt()`. Sending happens in `tools`, after approval.
- With a database checkpointer, approval can come days later, even after a restart.

### 5. My results

| Question | Route | Result |
|---|---|---|
| Anukta months + clouds | agent → tools → agent → END (no approval) | 27 months; Google Cloud and DigitalOcean ✅ |
| Email an interview invite | search → send_email → ⏸️ paused with the email | no → not sent · yes → 📧 sent (simulated) |

- The incomplete answer from Lesson 24 is fixed. I added "If several items match, list all of them" (see Watch out: that wasn't the only change).
- The human sees the recipient, subject and body before anything happens.

### 6. Improvements found

- The "no" reply ("I'm sorry, but I can't send the email") sounded like an error → make the tool result say it was rejected, and have the agent ask about changes. The code now does this; rerun and check the reply.
- "Dear NAVEENKUMAR" (capitals copied from the header) → approval also catches quality problems → allow edit before approve: `Command(resume={"approve": True, "body": "..."})` (deep track).
- The agent found and used a real email address (PII) → without approval, an agent could message anyone in the documents.

### 7. Multi-agent

Too many tools (~10–15+) or a huge prompt → one agent gets confused.
👔 A team: a manager (supervisor) hands work to a researcher, an analyst, a writer.

| Pattern | How |
|---|---|
| ⭐ Supervisor | A manager routes each step to a specialist and decides when it's done |
| Sequential | A → B → C |
| Handoff | One agent passes the conversation to another |

In LangGraph: each specialist is a node or subgraph; the supervisor is a node + conditional edge.

| Benefits | Costs |
|---|---|
| Focused prompts/tools → better decisions | More calls → cost and latency (already ~4× in Lesson 24) |
| A different model per role | Agents misunderstand each other |
| A different permission per role | Harder to debug → traces essential |

Start with one agent. Split only when evals show it struggling or roles need different permissions.

### 8. CrewAI vs LangGraph

| | LangGraph | CrewAI |
|---|---|---|
| You describe | The flow (nodes, edges, state) | The team (roles, goals, tasks) |
| Control | Fine-grained | Higher-level |
| Approval / pause-resume / saved state | ✅ Built in | More limited |
| Prototype speed | Slower | ⚡ Fast |
| Typical use | Production | Demos, prototypes, research crews |

- CrewAI shape: `Agent(role, goal, backstory, tools)` → `Task(description, expected_output, agent)` → `Crew(agents, tasks, process=sequential).kickoff()`
- Others: OpenAI Agents SDK, Google ADK, Pydantic AI, AutoGen. The concepts carry over.

### 9. Quiz answers

- **Checkpointer:** saves state after every step per thread → pause/resume (approval later), crash recovery, conversation history.
- **Side effects after `interrupt()`:** the node re-runs from the top on resume, so anything before it would run twice (a duplicate email).
- **When to split agents:** too many tools or confused prompts (shown by evals), or roles needing different permissions or models.
- **LangGraph vs CrewAI:** LangGraph = explicit control of flow, state and approvals for production. CrewAI = fast role-based prototyping with less control.

### 10. Watch out

- `InMemorySaver` loses everything on restart → use a database checkpointer in production.
- The same `thread_id` = the same conversation. Reuse it by accident and you mix conversations. `ask()` would also append the system prompt again.
- Every risky tool must go through the approval route. The route matches the name `send_email` only, so a new risky tool has to be added there.
- **The approval preview can be cut off.** `json.dumps(payload, indent=2)[:400]` shows only the first 400 characters, so a long body is approved without being read in full.
- **The Lesson 24 fix had three changes, not one:** the new prompt line, "cloud platform" → "cloud platforms" in the question, and truncation `[:600]` → `[:800]`. I can't say which one fixed it.
- `send_email` is a stub that prints. No real email is sent.
- `recursion_limit` counts graph steps (nodes), not LLM calls. Going over it raises an error that `ask()` doesn't catch.
- The search tool still has no permission filter (same as Lesson 24).
- I'm on the `bad-threshold` branch. Commit first, then switch to `main` and merge: `main` doesn't have this branch's commits.

### 11. Interview-ready lines

- "LangGraph models an agent as a graph: nodes do work, conditional edges route, and a typed state with reducers flows between them."
- "A checkpointer saves state after every step per thread, which enables human-in-the-loop: before a risky action like sending an email, a node calls interrupt, the graph pauses showing the action, and it resumes with the human's decision on the same thread."
- "In my demo with a simulated email tool, rejecting left it unsent and approving sent it. Side effects must come after the interrupt because the node re-runs on resume."
- "For multi-agent work I'd use a supervisor with specialists that have their own prompts, tools, models and permissions, but I'd start with one agent and split only when evals show it struggling."
- "I'd choose LangGraph over CrewAI for production because of that control; CrewAI is faster for prototyping."

### Telugu recap: తెలుగులో సారాంశం

- LangGraph లో agent ఒక **graph**: nodes పని చేస్తాయి, edges దారి చూపిస్తాయి, state వాటి మధ్య వెళ్తుంది.
- **Checkpointer** ప్రతి step తర్వాత state ని save చేస్తుంది.
- ప్రమాదకరమైన పనికి ముందు `interrupt()` → మనిషి అనుమతి → అదే `thread_id` తో కొనసాగుతుంది.
- Resume అప్పుడు node మొదటి నుండి run అవుతుంది, కాబట్టి `interrupt()` ముందు ఏ action చేయకూడదు.
- ముందు ఒక్క agent తో మొదలుపెట్టు. అవసరమైతేనే విడగొట్టు.

### Experiments to try

1. Remove `[:400]` from the approval print and run the email question again. Was any of the body hidden before?
2. Add `print("approval node running")` above `interrupt()`. Answer `yes` and count how many times it prints.
3. Remove only the "list all of them" line from `SYSTEM` and ask the Anukta question again. Does DigitalOcean still appear?
