import asyncio
import asyncpg
from fastembed import TextEmbedding

PG_DSN = "postgresql://app:app@localhost:5432/ailab"

FAQ = [
    "Refunds are processed within 5-7 working days.",
    "You can reset your password from the login screen using 'Forgot password'.",
    "KYC verification requires a PAN card and Aadhaar.",
    "UPI payments may fail if your bank server is down.",
    "To close your account, contact support with your registered email.",
    "The app supports dark mode in Settings > Appearance.",
    "Transaction limits are Rs 1 lakh per day for UPI.",
    "If money is deducted but payment failed, it is auto-reversed within 48 hours.",
    "Cashback is credited within 24 hours."
]

def to_pg_vector(numbers) -> str:
    # pgvector accepts a vector written as text: "[0.1,0.2,0.3]"
    return "[" + ",".join(str(float(x)) for x in numbers) + "]"

async def main():
    model = TextEmbedding()
    conn = await asyncpg.connect(PG_DSN)

    # 1. Turn on pgvector (once per database)
    await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # 2. Create the table: text + its embedding (384 numbers)
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS faq (
            id          SERIAL PRIMARY KEY,
            content     TEXT NOT NULL UNIQUE,
            embedding   VECTOR(384) NOT NULL
        )
    """)
    # await conn.execute("TRUNCATE faq") # start clean if you run it again

    # 3. Embed every FAQ ONCE and save it
    vectors = list(model.embed(FAQ))
    for text, vec in zip(FAQ, vectors):
        await conn.execute(
            """INSERT INTO faq (content, embedding) VALUES ($1, $2::vector)
                ON CONFLICT (content) DO NOTHING""",
            text, to_pg_vector(vec),
        )

    count = await conn.fetchval("SELECT count(*) FROM faq")
    print(f"Saved {count} FAQs with embeddings")
    await conn.close()

asyncio.run(main())
