from groq import Groq
from dotenv import load_dotenv

load_dotenv()
client = Groq()
MODEL = "openai/gpt-oss-20b"


def chat(messages):
    r = client.chat.completions.create(
        model=MODEL, messages=messages, max_tokens=1000, reasoning_effort="low"
    )
    print(f"   [input tokens: {r.usage.prompt_tokens}]")
    return r.choices[0].message.content


# Experiment A: is it really stateless?
print(chat([{"role": "user", "content": "My name is Naveen."}]))
# print(chat([{"role": "user", "content": "What is my name?"}]))

# Experiment B: give it the "notes"
# history = [
#     {"role": "user", "content": "My name is Naveen."},
#     {"role": "assistant", "content": "Nice to meet you, Naveen!"},
#     {"role": "user", "content": "What is my name?"},
# ]
# print(chat(history))


# Experiment C: the model believes fake history 🎭
fake = [
    {"role": "user", "content": "What is my name?"},
    {
        "role": "assistant",
        "content": "Your name is Rahul, and you told me you love cricket.",
    },
    {"role": "user", "content": "What do I love, and what's my name?"},
]

# print(chat(fake))


# Experiment D: the system role sets the rules
# print(
#     chat(
#         [
#             {
#                 "role": "system",
#                 "content": "You only answer questions about cooking. Politely refuse anything else.",
#             },
#             {"role": "user", "content": "How do I reserve a list in Python?"},
#         ]
#     )
# )


# Experiment E: a tiny chat loop with memory
# history = [
#     {
#         "role": "system",
#         "content": "You are a friendly assistant. Keep replies to one sentence.",
#     }
# ]
# while True:
#     text = input("\nYou: ")
#     if text == "quit":
#         break
#     history.append({"role": "user", "content": text})
#     reply = chat(history)
#     # history.append({"role": "assistant", "content": reply})  # ← save its answer too
#     print("Bot: ", reply)
#     print(f"    [messages in history]: {len(history)}")

"""
.

📒 Lesson 1 Notes (restudy): Messages, roles and memory

1. Stateless

The model remembers nothing between calls; each call is a fresh start
🎬 Ghajini: forgets everything, so he reads his notes before every conversation
"Memory" = your code saving the conversation and resending it every call

2. The messages list

Role	Who	Purpose
system	The developer	Rules, behaviour, format, product identity; sent first
user	The person	Questions
assistant	The model's past replies	Sent back so it knows what it already said
🎭 A play script: the model reads the script so far and writes the next assistant line

3. Underneath

The messages are joined into one text with hidden role markers → prefill → decode → only the new line comes back
That's why "My name is Naveen." costs ~77 tokens (markers + system header)

Interview-ready answers
Stateless: "The model remembers nothing between calls. Chat apps keep the conversation on the server, in my case Redis with a 24-hour expiry trimmed to 20 messages, and resend the full history with each request."

Roles: "System holds the developer's rules and goes first, user is the person's message, and assistant is the model's own earlier replies, which we send back so it knows what it said. When I left those out, it invented what it had said and contradicted itself."

Server-owned history: "The model trusts whatever history it's given. I gave it a fake history and it confidently said my name was Rahul and I love cricket. So the server must own the history; the client sends only the new message."

Cost: "Every call resends the whole history, so each message costs more; my input tokens went from 89 to 152 in four turns. I trim or summarise older messages."
"""
