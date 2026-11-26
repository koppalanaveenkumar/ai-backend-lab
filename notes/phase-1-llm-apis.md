# Phase 1 Notes: LLM APIs

Revision notes for interviews. Every example comes from my own code in [main.py](../main.py).

## Summary

| # | Lesson | Key idea | Endpoint |
|---|--------|----------|----------|
| 1 | API basics + chat memory | The API is **stateless**. I resend the full history on every call. | `POST /chat` |
| 2 | Streaming | Send tokens as they are generated. This cuts *perceived* wait time, not total time. | `POST /chat/stream` |
| 3 | Structured output | A JSON schema forces the shape; Pydantic still validates the result. | `POST /extract` |
| 4 | Tool calling | The model **asks** for a tool; **my code** runs it and sends the result back. | `POST /agent` |
| 5 | Prompt engineering | Clear role, definitions, rules, examples and delimiters. **Measure** prompts, don't guess. | `POST /classify` |
| 6 | Production basics | History in Redis (TTL + trim); every call's tokens, cost and latency in Postgres. | `GET /usage/summary` |

---

## 1. LLM API basics + chat memory

### What goes in, what comes out

```
REQUEST                                 RESPONSE
model:      "openai/gpt-oss-20b"        choices[0].message.content  → the reply
messages:   [system, user, assistant…]  choices[0].finish_reason    → why it stopped
max_tokens: 2000                        usage.prompt_tokens         → input tokens
                                        usage.completion_tokens     → output tokens
```

**Message roles**
- `system`: the rules and persona. It goes first and the user doesn't see it.
- `user`: what the person typed.
- `assistant`: what the model said earlier.
- `tool`: a result from one of my functions (lesson 4).

**`finish_reason`**
- `stop`: the model finished normally.
- `length`: the model hit `max_tokens` and the answer is **cut off**. Raise the limit or ask for a shorter answer.
- `tool_calls`: the model wants me to run a tool.

### The model remembers nothing

The API is **stateless**. "Memory" is just me sending the whole conversation again on every call.

```
Turn 1 sends: [system, user1]
Turn 2 sends: [system, user1, assistant1, user2]
Turn 3 sends: [system, user1, assistant1, user2, assistant2, user3]
```

This means **input tokens grow every turn**, and so does cost. Long chats get expensive and can overflow the **context window** (the most tokens a model can read at once). That's why lesson 6 trims history.

### Tokens

- A token is a piece of a word. In English, 1 token ≈ 4 characters ≈ ¾ of a word.
- Hindi and Hinglish text usually needs **more tokens** for the same meaning.
- I'm billed for input tokens and output tokens separately, and output tokens cost more.
- **Reasoning models** like gpt-oss "think" before answering, and that thinking uses output tokens too. `reasoning_effort="low"` cuts that down. It's also why a low `max_tokens` can end in an empty or cut-off reply.

---

## 2. Streaming

```python
stream = await client.chat.completions.create(..., stream=True)
async for chunk in stream:
    text = chunk.choices[0].delta.content   # a small piece, or None
    if text:
        full_reply += text                  # collect it so I can save it later
        yield text                          # send it to the user now
```

**Why stream?**
- **Time to first token (TTFT)** drops from seconds to milliseconds, so the app *feels* fast.
- Total generation time stays the **same**.

**Things to remember**
- Each chunk holds a `delta` (a small piece of text), not the full message.
- Some chunks are empty, for example while the model is thinking. Skip them.
- Save the full reply to history **after** the stream ends.
- Once streaming starts, I **can't change the HTTP status code**. An error halfway through has to be sent as part of the stream.
- Production apps usually use **SSE** (`text/event-stream`), which browsers can read with `EventSource`. I used `text/plain` to keep things simple.
- If the user disconnects, stop the generation so I don't pay for tokens nobody reads.
- Token usage often arrives only at the end of the stream, or not at all. Cost logging needs extra care for streams.

---

## 3. Structured JSON output

There are three levels, from weakest to strongest:

| Method | Valid JSON? | Right shape? |
|--------|-------------|--------------|
| Ask in the prompt ("reply in JSON") | Usually | No guarantee |
| JSON mode | Yes | No guarantee |
| **JSON schema, `strict: true`** (what I used) | Yes | Yes |

**How my `/extract` works**
1. Define a Pydantic model (`ResumeData`).
2. `ResumeData.model_json_schema()` turns it into a JSON schema.
3. Pass that in `response_format` with `"strict": True`.
4. **Validate anyway** with `ResumeData.model_validate_json(raw)`. Never trust the model's output blindly.

**Things to remember**
- `ConfigDict(extra="forbid")` adds `additionalProperties: false` to the schema, which strict mode needs.
- `Field(description=...)` ends up in the schema, and **the model reads it**. Descriptions work as small prompts.
- `Literal["low", "medium", "high"]` becomes an enum, so the model can only pick from those values.
- To reduce made-up data, write "Never invent data" and give a default for missing fields: an empty string, 0, or an empty list.
- Structured output is how an LLM becomes a **reliable part of a backend**, because other code can use its output safely.

---

## 4. Tool calling

**The model never runs code.** It only *asks*. My code decides what actually runs.

```
 ┌──────────┐  messages + TOOLS list   ┌────────┐
 │ My code  │ ───────────────────────▶ │  LLM   │
 │          │ ◀─────────────────────── │        │
 └──────────┘  tool_calls: name + args └────────┘
      │
      │ 1. look up the name in AVAILABLE_TOOLS
      │ 2. run the Python function
      │ 3. add {"role": "tool", "tool_call_id": ..., "content": result}
      ▼
   call the LLM again ── repeat until there are no tool_calls ──▶ final answer
```

**The loop, step by step**
1. Send the messages plus `tools=TOOLS`. Each tool has a name, a description and a JSON schema for its parameters.
2. If the reply has no `tool_calls`, it's the final answer, so return it.
3. Otherwise, add the assistant's message **with its `tool_calls`** to the history.
4. For each call: `json.loads(arguments)`, run the function, then add a `tool` message with the **matching `tool_call_id`**.
5. Go back to step 1. Stop after **5 rounds** as a safety limit.

**Things to remember**
- `arguments` arrives as a **JSON string**, not a dict. Parse it, and expect it to sometimes be bad JSON or have wrong arguments.
- An unknown tool or a failed lookup should come back to the model **as data** (`{"error": ...}`). The model can then recover or tell the user.
- The model picks a tool based mostly on its **description**, so clear descriptions mean better tool choices.
- The model can ask for **several tools in one turn** (parallel tool calls).
- Security: a tool that *changes* things (payments, emails, deletes) needs permission checks and often a human to confirm. Give the model only the tools it needs.
- This loop is the core of every **agent** (Phase 5).

---

## 5. Prompt engineering

**v1** was `"Classify this ticket."` **v2** scored better. Here's what v2 added:

| Technique | In my prompt |
|-----------|--------------|
| **Role + context** | "You are a support ticket classifier for an online payments app." |
| **Define every label** | What counts as billing, technical, account and other |
| **Explicit rules** | When priority is high, medium or low |
| **Few-shot examples** | Three example tickets with the right answer |
| **Delimiters** | The ticket goes inside `<ticket>` tags and is treated as data, never as instructions |
| **Fallbacks** | "If unsure, choose other." |
| **Tie-breakers** | "If several issues, choose the one involving money." |

**Measure, don't guess**
- `test_prompts.py` runs the same tickets through v1 and v2 and prints a score for each.
- This is a small **eval**: a fixed test set, an expected answer for each, and a score.
- Treat prompts like code. Give them versions, test every change, and keep the test set growing with hard cases: Hinglish, tickets with two issues, injection attempts.

**Prompt injection, basics**
- An attacker hides instructions in the input, like "Ignore all previous instructions…".
- Defenses: delimiters, a rule that says input is only data, structured output (so the model can only return allowed values), and tests that try the attack.
- These **reduce** the risk but never remove it completely. More on this in lesson 18.

---

## 6. Production basics: Redis + Postgres

### Chat history in Redis

```
key:   chat:{session_id}
value: JSON list of messages
TTL:   24 hours (ex=HISTORY_TTL_SECONDS)
trim:  system prompt + last 20 messages (MAX_HISTORY_MESSAGES)
```

**Why Redis and not a Python dict?**
- It **survives server restarts**. A dict is wiped on every reload.
- It's **shared across many servers**. With 3 API instances behind a load balancer, a dict on server A can't be seen from server B.
- It's fast, and it has **TTL** built in, so old chats delete themselves.

**Why trim?** Cost and context-window limits (see lesson 1). The trade-off is that the model forgets older messages. A better approach later is to **summarize** old messages instead of dropping them.

### Token and cost tracking in Postgres

Table `llm_usage`: `session_id, endpoint, model, input_tokens, output_tokens, cost_usd, latency_ms, created_at`

```
cost = input_tokens  / 1,000,000 × input price
     + output_tokens / 1,000,000 × output price
```

Example: 1,000 input and 500 output tokens at $0.075 / $0.30 per million costs about **$0.000225**.

- Latency is measured with `time.perf_counter()` around the LLM call.
- `GET /usage/summary` returns total requests, tokens, cost and average latency.
- **Why a database and not logs?** So I can query it: cost per user, cost per day, which endpoint costs the most. Later this feeds budget caps and dashboards (lessons 19–20).

### FastAPI lifespan

```python
@asynccontextmanager
async def lifespan(app):
    app.state.redis = Redis.from_url(...)          # startup
    app.state.pg = await asyncpg.create_pool(...)  # a pool, not one connection
    yield                                          # the app runs here
    await app.state.redis.aclose()                 # shutdown
    await app.state.pg.close()
```

- Open connections **once at startup**, not on every request.
- A **connection pool** reuses connections, because opening a new Postgres connection is slow.

---

## Interview questions with short answers

**Does the LLM remember earlier messages?**
No. The API is stateless. The app stores the history and sends it again on every call, so cost grows with conversation length.

**How do you keep chat history from getting too expensive?**
Keep only the last N messages, summarize older ones, set a TTL, and track tokens per request.

**Why stream responses?**
It makes the first token arrive much sooner, so the app feels fast. Total time doesn't change. The catch is that you can't change the HTTP status once streaming has started.

**How do you get reliable JSON from an LLM?**
Use structured output with a strict JSON schema, generated from Pydantic. Then validate the result anyway, and handle failures with a retry or an error.

**Explain tool calling.**
The model gets tool names, descriptions and argument schemas. It returns a request to call one. My code runs the function and sends the result back as a `tool` message with the same id. This repeats until the model gives a final answer, with a maximum step count.

**Can the model run my functions directly?**
No. It only suggests calls. My code decides what runs, which is where permission checks belong.

**What makes a good system prompt?**
A clear role, a definition for every label, explicit rules, a few examples, delimiters around user input, and a fallback for unclear cases. Then measure it against a test set.

**How do you know prompt B is better than prompt A?**
Run both on the same labeled test set and compare scores. That's an eval.

**What is prompt injection and how do you reduce it?**
User input that tries to override your instructions. Reduce it with delimiters, a "treat input as data" rule, structured output, least-privilege tools, and attack test cases. You can't remove it 100%.

**Why Redis for chat history and not in-memory?**
It survives restarts, works across several server instances, and has a TTL built in.

**What would you log for every LLM call?**
Model, endpoint, user or session, input and output tokens, cost, latency, and finish reason. Log it to a queryable store so you can do budgets and dashboards.

**What does `finish_reason: length` mean?**
The answer was cut off at `max_tokens`. With reasoning models, the thinking also uses that budget.

---

## Bugs I hit and what they taught me

1. **`InvalidPasswordError: password authentication failed for user "app"`**
   - Cause: a Postgres installed on Windows was also using port 5432, so my app connected to it instead of the Docker container.
   - Lesson: when a login fails but the password is right, check **which server you're actually connecting to**. `netstat -ano | findstr 5432` shows what owns the port. Mapping Docker to its own port (`5433:5432`) avoids the clash.

2. **`AttributeError: 'State' object has no attribute 'redis'`** at shutdown
   - Cause: I set `app.state.Redis` and closed `app.state.redis`.
   - Lesson: Python names are case-sensitive. Use lowercase for variables and attributes, and keep capitals for classes.

## Known gaps to fix before the Phase 1 checkpoint

- `/chat/stream` still uses the in-memory `sessions` dict and doesn't log usage. Move it to Redis and Postgres like `/chat`.
- ~~`PROMPT_V2` had a typo in its first example~~ (fixed).
- `log_usage` assumes `response.usage` is never `None`, but the response code checks for `None`. Pick one approach and use it in both places.
