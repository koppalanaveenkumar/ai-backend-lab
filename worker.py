import asyncio
import json

import asyncpg
from fastembed import TextEmbedding

from chunking import (
    read_lines_with_pages,
    clean_lines_with_pages,
    chunk_by_section_with_pages,
)
from sqs_queue import sqs, get_queue_url
from config import DATABASE_URL, MODEL_CACHE

PG_DSN = "postgresql://app:app@localhost:5432/ailab"
MAX_ATTEMPTS = 3

embedder = TextEmbedding(cache_dir=MODEL_CACHE)


def to_pg_vector(numbers) -> str:
    return "[" + ",".join(str(float(x)) for x in numbers) + "]"


async def process(conn, doc_id: str, path: str, filename: str) -> int:
    await conn.execute(
        "UPDATE documents SET status = 'processing', updated_at = now() WHERE id = $1",
        doc_id,
    )

    # 1. Read + clean + chunk by section (keeping page numbers)
    lines = clean_lines_with_pages(read_lines_with_pages(path))
    sections = chunk_by_section_with_pages(lines)
    records = [(page, idx, chunk) for idx, (page, chunk) in enumerate(sections)]
    if not records:
        raise ValueError("No text found in the PDF (is it a scanned image?)")

    # 2. Embed (the slow, CPU-heavy part, which is why it lives in a worker)
    vectors = list(embedder.embed([c for _, _, c in records]))

    # 3. Save everything in ONE transaction (all or nothing)
    async with conn.transaction():
        # Idempotent: remove old chunks for this file, then insert fresh ones.
        # Running this twice gives the same result, so duplicate messages are harmless.
        await conn.execute("DELETE FROM doc_chunks WHERE document_id = $1", doc_id)
        await conn.executemany(
            """INSERT INTO doc_chunks (document_id, source, page, chunk_index, content, embedding)
               VALUES ($1, $2, $3, $4, $5, $6::vector)""",
            [
                (doc_id, filename, page, idx, content, to_pg_vector(vec))
                for (page, idx, content), vec in zip(records, vectors)
            ],
        )
        await conn.execute(
            """UPDATE documents SET status = 'ready', chunk_count = $2, error = NULL,
               updated_at = now() WHERE id = $1""",
            doc_id,
            len(records),
        )
    return len(records)


async def main():
    conn = await asyncpg.connect(DATABASE_URL)
    queue_url = get_queue_url()
    print("Worker started, waiting for jobs...")

    while True:
        # Long polling: wait up to 10 s for a message instead of asking constantly
        resp = await asyncio.to_thread(
            sqs.receive_message,
            QueueUrl=queue_url,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=10,
            AttributeNames=["ApproximateReceiveCount"],
        )

        for msg in resp.get("Messages", []):
            body = json.loads(msg["Body"])
            doc_id = body["document_id"]
            attempt = int(msg["Attributes"]["ApproximateReceiveCount"])
            print(f"\nJob {doc_id[:8]} ({body['filename']}), attempt {attempt}")

            try:
                count = await process(conn, doc_id, body["path"], body["filename"])
                # Success: delete the message, so it's never delivered again
                await asyncio.to_thread(
                    sqs.delete_message,
                    QueueUrl=queue_url,
                    ReceiptHandle=msg["ReceiptHandle"],
                )
                print(f"  ready: {count} chunks")

            except Exception as e:
                print(f"  FAILED: {e}")
                if attempt >= MAX_ATTEMPTS:
                    # Give up: mark failed and remove the message
                    # (real SQS: a redrive policy moves it to a dead-letter queue instead)
                    await conn.execute(
                        "UPDATE documents SET status = 'failed', error = $2, updated_at = now() WHERE id = $1",
                        doc_id,
                        str(e)[:500],
                    )
                    await asyncio.to_thread(
                        sqs.delete_message,
                        QueueUrl=queue_url,
                        ReceiptHandle=msg["ReceiptHandle"],
                    )
                    print("  gave up after", attempt, "attempts")
                else:
                    # Don't delete: after the visibility timeout (15 s) it comes back for a retry
                    await conn.execute(
                        "UPDATE documents SET status = 'retrying', error = $2, updated_at = now() WHERE id = $1",
                        doc_id,
                        str(e)[:500],
                    )
                    print("  will retry after the visibility timeout")


if __name__ == "__main__":
    asyncio.run(main())
