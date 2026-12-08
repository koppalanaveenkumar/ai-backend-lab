import os, sys, json
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")
MODEL = "qwen2.5:7b"

# ---------- 1. The real function (your code does the work) ----------
PRICES = {"small": 199, "medium": 349, "large": 499}


def order_pizza(
    flavour,
    size,
    quantity,
    toppings=None,
    extra_cheese=False,
    address=None,
    delivery_type="delivery",
):
    if quantity < 1 or quantity > 10:
        return {"error": "quantity must be between 1 and 10"}
    if delivery_type == "delivery" and not address:
        return {
            "error": "delivery needs an address (street and city), or choose pickup"
        }

    total = PRICES[size] * quantity + (50 * quantity if extra_cheese else 0)
    return {
        "status": "order placed",
        "flavour": flavour,
        "size": size,
        "quantity": quantity,
        "toppings": toppings or [],
        "extra_cheese": extra_cheese,
        "deliver_to": address or "pickup",
        "total_inr": total,
        "delivery_type": delivery_type,
    }


# ---------- 2. Name → function ----------
TOOL_IMPL = {"order_pizza": order_pizza}

# ---------- 3. The menu the LLM sees ----------
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "order_pizza",
            "description": "Place a pizza order. Ask for anything required that the customer didn't say.",
            "parameters": {
                "type": "object",
                "properties": {
                    "flavour": {
                        "type": "string",
                        "description": "Pizza flavour, e.g. margherita",
                    },
                    "size": {"type": "string", "enum": ["small", "medium", "large"]},
                    "quantity": {
                        "type": "integer",
                        "description": "How many pizzas, 1 to 10",
                    },
                    "toppings": {"type": "array", "items": {"type": "string"}},
                    "extra_cheese": {"type": "boolean"},
                    "address": {
                        "type": "object",
                        "properties": {
                            "street": {"type": "string"},
                            "city": {"type": "string"},
                            "pincode": {"type": "string"},
                        },
                        "required": ["street", "city"],
                    },
                    "delivery_type": {
                        "type": "string",
                        "enum": ["delivery", "pickup"],
                        "description": "pickup if the customer will collect it",
                    },
                },
                "required": ["flavour", "size", "quantity"],
                "additionalProperties": False,
            },
        },
    }
]

SYSTEM = (
    "You are a pizza shop assistant. Use the tool to place orders. "
    "If a tool returns an error, the order was NOT placed: say so and ask how to fix it. "
    "Never confirm an order unless the tool returned status 'order placed'."
)


# ---------- 4. The loop ----------
def ask(question, max_steps=5):
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]

    for step in range(1, max_steps + 1):
        r = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            max_tokens=2000,
            # reasoning_effort="low",
        )
        msg = r.choices[0].message

        if not msg.tool_calls:  # no tool requested → final answer
            return msg.content

        messages.append(
            {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in msg.tool_calls
                ],
            }
        )

        for tc in msg.tool_calls:
            fn = TOOL_IMPL.get(tc.function.name)
            try:
                args = json.loads(tc.function.arguments)
                result = fn(**args) if fn else {"error": "unknown tool"}
            except (json.JSONDecodeError, TypeError) as e:
                result = {"error": f"bad arguments: {e}"}
            print(f"  [step {step}] {tc.function.name}({tc.function.arguments})")
            print(f"           → {result}")

            # ---- NEW: confirmation built from real data, not model text ----
            if result.get("status") == "order placed":
                where = "pickup" if result["delivery_type"] == "pickup" else "delivery"
                extras = ", ".join(result["toppings"]) or "no toppings"
                cheese = " + extra cheese" if result["extra_cheese"] else ""
                return (
                    f"✅ Order placed: {result['quantity']} × {result['size']} "
                    f"{result['flavour']} ({extras}{cheese}, {where}). "
                    f"Total ₹{result['total_inr']}."
                )

            messages.append(
                {"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result)}
            )

    return "Stopped: too many steps."


# ---------- 5. Run ----------
for q in sys.argv[1:]:
    print(f"\n=== {q}")
    print("ANSWER:", ask(q))
