import json
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
client = Groq()
MODEL = "openai/gpt-oss-20b"

TEXT = """""
Hi, this is Naveenkumar From Hyderabad. I ordered a blue electric kettle (order #A-1042)
on 3rd Dec and it arrived with a cracked lid!! Please refund Rs 1,499 asap.
- sent from my phone
"""


def ask(messages, temperature=0, **extra):
    r = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        max_tokens=1500,
        reasoning_effort="low",
        temperature=temperature,
        **extra,
    )
    return r.choices[0].message.content, r.choices[0].finish_reason


print("=== A. Ask nicely ===")
for i in range(3):
    out, _ = ask(
        [
            {
                "role": "user",
                "content": f"Extract the customer's details from this message as JSON.\n\n{TEXT}",
            }
        ],
        temperature=1,
    )
    print(f"run {i+1}: {out[:120]!r}")
    try:
        print("   ✅ valid JSON, keys:", list(json.loads(out).keys()))
    except json.JSONDecodeError as e:
        print("   ❌ json.loads failed:", e)


print("\n=== B. JSON mode ===")
for i in range(3):
    out, _ = ask(
        [
            {
                "role": "user",
                "content": f"Extract the customer's details from this message as JSON.\n\n{TEXT}",
            }
        ],
        temperature=1,
        response_format={"type": "json_object"},
    )
    print(f"run {i+1}: keys = {list(json.loads(out).keys())}")


# Experiment C: level 3 + 4, strict schema + Pydantic
class Complaint(BaseModel):
    model_config = ConfigDict(extra="forbid")  # no extra fields allowed
    customer_name: str
    city: str
    order_id: str
    issue: Literal["damaged", "late", "wrong_item", "other"]
    refund_amount_inr: float
    urgency: Literal["low", "medium", "high"]


def extract(model_cls, text):
    out, finish = ask(
        [
            {
                "role": "system",
                "content": "Extract the fields from the customer's message.",
            },
            {"role": "user", "content": text},
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": model_cls.__name__,
                "schema": model_cls.model_json_schema(),
                "strict": True,
            },
        },
    )
    return model_cls.model_validate_json(out), finish


print("\n=== C. Strict schema ===")
c, finish = extract(Complaint, TEXT)
print(c)
print(
    "refund x 2 =",
    c.refund_amount_inr * 2,
    " | type",
    type(c.refund_amount_inr).__name__,
)


# Experiment D: the "form forces an answer" trap
class WithPhoneRequired(Complaint):
    phone: str


class WithPhoneOptional(Complaint):
    phone: Optional[str] = Field(
        description="Customer phone number, or null if it is not in the message"
    )


print("\n=== D. Missing information ===")
a, _ = extract(WithPhoneRequired, TEXT)
b, _ = extract(WithPhoneOptional, TEXT)
print("phone (required):", repr(a.phone))
print("phone (optional):", repr(b.phone))
