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
