import asyncio

import json
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from groq import AsyncGroq
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()
client = AsyncGroq()


@app.get("/stream")
async def stream(q: str):
    async def events():
        full = ""
        resp = None
        try:
            resp = await client.chat.completions.create(
                model="openai/gpt-oss-20b",
                messages=[{"role": "user", "content": q}],
                max_tokens=1500,
                reasoning_effort="low",
                stream=True,
            )
            async for chunk in resp:
                piece = chunk.choices[0].delta.content if chunk.choices else None
                if piece:
                    full += piece
                    yield f"data: {json.dumps({'text': piece})}\n\n"
                    await asyncio.sleep(
                        0.1
                    )  # TEACHING ONLY: slow it down so you can watch
            yield "data: [DONE]\n\n"
            print(f"✅ finished: {len(full)} characters → save to history")
        except asyncio.CancelledError:
            print(
                f"🛑 client disconnected after {len(full)} characters → stop the LLM call"
            )
            if resp is not None:
                await resp.close()  # stop reading from Groq = stop paying
            raise

    return StreamingResponse(events(), media_type="text/event-stream")
