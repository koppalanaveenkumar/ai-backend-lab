import json
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
client = Groq()
MODEL = "openai/gpt-oss-20b"


# ---------- 1. Our Python functions (fake data for learning) ----------
WEATHER = {
    "hyderabad": "31°C, sunny",
    "pune": "26°C, light rain",
    "bengaluru": "24°C, cloudy",
}
ORDERS = {
    "A-1042": "Delivered on 5 Dec (item damaged, refund requested)",
    "B-2001": "Out for delivery",
}
RATES = {("INR", "USD"): 0.012, ("USD", "INR"): 84.0}


def get_weather(city: str):
    return WEATHER.get(city.lower(), f"No weather data for {city}")


def get_order_status(order_id: str):
    return ORDERS.get(order_id.upper(), f"Order {order_id} not found")


def convert_currency(amount: float, from_currency: str, to_currency: str):
    rate = RATES.get((from_currency.upper(), to_currency.upper()))
    if rate is None:
        return f"No rate for {from_currency} to {to_currency}"
    return f"{amount} {from_currency} = {round(amount * rate, 2)} {to_currency}"


# ---------- 2. Tool descriptions: the ONLY thing the model sees ----------
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get the current weather for a city.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "City name e.g. Hyderabad",
                    }
                },
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": "Look up the delivery status of a customer's order by its order ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "Order ID, e.g. A-1042",
                    }
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "convert_currency",
            "description": "Convert an amount of money between currencies. Use this instead of calculating yourself.",
            "parameters": {
                "type": "object",
                "properties": {
                    "amount": {
                        "type": "number",
                    },
                    "from_currency": {
                        "type": "string",
                        "description": "e.g. INT",
                    },
                    "to_currency": {
                        "type": "string",
                        "description": "e.g. USD",
                    },
                },
                "required": ["amount", "from_currency", "to_currency"],
            },
        },
    },
]

# ---------- 3. Name → function: the "pharmacist's shelf" ----------
FUNCTIONS = {
    "get_weather": get_weather,
    "get_order_status": get_order_status,
    "convert_currency": convert_currency,
}


def run_tool(name, args_json):
    fn = FUNCTIONS.get(name)
    if fn is None:
        return f"Unknown tool: {name}"  # never run something we don't recognise
    try:
        args = json.loads(args_json)  # the model's arguments arrive as JSON text
        return str(fn(**args))  # **args = pass {"city": "Pune"} as city="Pune"
    except Exception as e:
        return f"Tool error: {e}"  # tell the model, don't crash


def call_llm(messages):
    return client.chat.completions.create(
        model=MODEL,
        messages=messages,
        tools=TOOLS,
        tool_choice="auto",
        max_tokens=1000,
        reasoning_effort="low",
        temperature=0,
    )


print("=== A. One tool call, step by step ===")
messages = [
    {
        "role": "system",
        "content": "You are a helpful assistant. Use tools for live or private data.",
    },
    {"role": "user", "content": "What's the weather in Hyderabad?"},
]

# ① + ② ask the model
r = call_llm(messages)
msg = r.choices[0].message
print("finish_reason:", r.choices[0].finish_reason)
print("content      :", repr(msg.content))
for tc in msg.tool_calls or []:
    print(
        f"tool request : id={tc.id}  name={tc.function.name}  args={tc.function.arguments}"
    )

# ③ our code runs each requested tool, and we keep the whole conversation
messages.append(
    {
        "role": "assistant",
        "content": msg.content or "",
        "tool_calls": [tc.model_dump() for tc in msg.tool_calls],
    }
)

for tc in msg.tool_calls:
    result = run_tool(tc.function.name, tc.function.arguments)
    print(f"our code ran : {tc.function.name} -> {result}")
    messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})

# ④ + ⑤ send the results back for the final answer
r2 = call_llm(messages)
print("final answer :", r2.choices[0].message.content)


# Experiment B: the full loop (any number of tools)
def ask(question: str, max_steps=5):
    messages = [
        {
            "role": "system",
            "content": "You are a helpful assistant. Use tools for live or private data.",
        },
        {"role": "user", "content": question},
    ]

    for step in range(1, max_steps + 1):
        msg = call_llm(messages).choices[0].message
        if not msg.tool_calls:  # no requests → final answer
            return msg.content, step
        messages.append(
            {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [tc.model_dump() for tc in msg.tool_calls],
            }
        )

        for tc in msg.tool_calls:
            result = run_tool(tc.function.name, tc.function.arguments)
            print(
                f"   step {step}: 🔧 {tc.function.name}({tc.function.arguments}) → {result}"
            )
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
    return "Stopped: too many steps.", max_steps


print("\n=== B. The loop ===")
for q in [
    "Hi! How are you?",
    "Where is my order A-1042, and what's the weather in Pune?",
    "Convert 1499 INR to USD.",
    "What's the weather in Chennai?",
]:
    print(f"\nQ: {q}")
    answer, calls = ask(q)
    print(f"   ✅ {answer}  [{calls} LLM calls]")
