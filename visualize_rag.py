"""
Draw what RAG does with your real data: writes viz/rag_map.html.

    python visualize_rag.py                        # the Lesson 11 test questions
    python visualize_rag.py "Does he know Java?"   # your own questions

Needs Postgres running and chunks stored by ingest_pdf.py.
"""
import asyncio
import json
import sys
from pathlib import Path

import asyncpg
import numpy as np

# Same model and settings as the real app, so the picture matches what /ask does
from rag_app import MIN_SIMILARITY, PG_DSN, TOP_K, embedder

QUESTIONS = [
    "What did he do at Respo Financial?",
    "Which cloud platforms does he know?",
    "What is his education?",
    "What is the capital of France?",
    "What is his salary?",
    "Does he know Java?",
]
OUTPUT = Path(__file__).parent / "viz" / "rag_map.html"

PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RAG Map</title>
<style>
  :root { --bg:#fff; --fg:#1a1a1a; --muted:#777; --line:#ddd; --hit:#1668dc; --miss:#b8b8b8; --q:#d9480f; }
  @media (prefers-color-scheme: dark) {
    :root { --bg:#161616; --fg:#eee; --muted:#999; --line:#333; --hit:#5b9dff; --miss:#555; --q:#ff8c42; }
  }
  body { background:var(--bg); color:var(--fg); font:15px/1.5 system-ui, sans-serif; max-width:820px; margin:0 auto; padding:16px; }
  button { font:inherit; margin:0 6px 6px 0; padding:6px 12px; border:1px solid var(--line); border-radius:6px; background:none; color:inherit; cursor:pointer; }
  button[aria-pressed="true"] { border-color:var(--q); color:var(--q); }
  svg { width:100%; height:auto; border:1px solid var(--line); border-radius:8px; }
  svg text { fill:var(--fg); font-size:12px; }
  .row { display:grid; grid-template-columns:70px 1fr 56px; gap:8px; align-items:center; margin:4px 0; cursor:pointer; }
  .track { position:relative; height:16px; }
  .bar { height:100%; border-radius:3px; background:var(--miss); }
  .sent .bar { background:var(--hit); }
  .cut { position:absolute; top:-3px; bottom:-3px; border-left:2px dashed var(--q); }
  #text, #verdict { border:1px solid var(--line); border-radius:8px; padding:12px; }
  small { color:var(--muted); }
</style>
<h1>What RAG sees</h1>
<p>1. Pick a question.</p>
<div id="buttons"></div>

<h2>2. Meaning map</h2>
<svg id="map" viewBox="0 0 800 450" role="img" aria-label="Chunks and question as points"></svg>
<small>Orange = question. Blue = chunks sent to the LLM. Grey = not sent.
384 numbers are squashed into 2, so distances here are only approximate. The bars below are the real scores.</small>

<h2>3. Similarity scores</h2>
<div id="bars"></div>
<small>Dashed line = threshold. Click a bar to read the chunk.</small>

<h2>4. What happens next</h2>
<div id="verdict"></div>
<h2>Chunk text</h2>
<div id="text">Click a point or a bar.</div>

<script>
const D = __DATA__;
const $ = id => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";

const all = D.chunks.map(c => c.xy).concat(D.questions.map(q => q.xy));
const range = i => [Math.min(...all.map(p => p[i])), Math.max(...all.map(p => p[i]))];
const [x0, x1] = range(0), [y0, y1] = range(1);
const sx = x => 50 + (x - x0) / (x1 - x0 || 1) * 680;
const sy = y => 400 - (y - y0) / (y1 - y0 || 1) * 350;

function el(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  parent.appendChild(e);
  return e;
}
const read = c => $("text").textContent = c.label + ": " + c.text;

function show(n) {
  const q = D.questions[n];
  const ranked = D.chunks.map((c, i) => ({...c, score: q.scores[i]})).sort((a, b) => b.score - a.score);
  ranked.forEach((c, r) => c.sent = r < D.topK && c.score >= D.threshold);
  const sent = ranked.filter(c => c.sent);

  [...$("buttons").children].forEach((b, i) => b.setAttribute("aria-pressed", i === n));
  const map = $("map"); map.replaceChildren(); $("bars").replaceChildren();
  const qx = sx(q.xy[0]), qy = sy(q.xy[1]);
  sent.forEach(c => el("line", {x1: qx, y1: qy, x2: sx(c.xy[0]), y2: sy(c.xy[1]), stroke: "var(--hit)", "stroke-dasharray": "4 4"}, map));

  ranked.forEach(c => {
    const x = sx(c.xy[0]), y = sy(c.xy[1]);
    const dot = el("circle", {cx: x, cy: y, r: 8, fill: c.sent ? "var(--hit)" : "var(--miss)", cursor: "pointer"}, map);
    el("title", {}, dot).textContent = c.label + " (" + c.score.toFixed(3) + ")";
    dot.onclick = () => read(c);
    el("text", {x: x + 11, y: y + 4}, map).textContent = c.label;

    const row = document.createElement("div");
    row.className = "row" + (c.sent ? " sent" : "");
    row.innerHTML = '<span></span><div class="track"><div class="bar"></div><div class="cut"></div></div><span></span>';
    row.firstChild.textContent = c.label;
    row.lastChild.textContent = c.score.toFixed(3);
    row.querySelector(".bar").style.width = Math.max(c.score, 0) * 100 + "%";
    row.querySelector(".cut").style.left = D.threshold * 100 + "%";
    row.onclick = () => read(c);
    $("bars").appendChild(row);
  });

  el("circle", {cx: qx, cy: qy, r: 10, fill: "var(--q)"}, map);
  el("text", {x: qx + 13, y: qy - 8}, map).textContent = "question";

  $("verdict").textContent = sent.length
    ? sent.length + " chunk(s) passed " + D.threshold + " (top " + D.topK + "). They go into the prompt and the LLM decides if the answer is there."
    : "No chunk passed " + D.threshold + ". The app answers 'not found' without calling the LLM.";
}

D.questions.forEach((q, i) => {
  const b = document.createElement("button");
  b.textContent = q.text;
  b.onclick = () => show(i);
  $("buttons").appendChild(b);
});
show(0);
</script>
</html>
"""


async def main(questions: list[str]):
    conn = await asyncpg.connect(PG_DSN)
    rows = await conn.fetch(
        "SELECT page, chunk_index, content, embedding::text AS embedding "
        "FROM doc_chunks ORDER BY source, page, chunk_index"
    )
    await conn.close()
    if len(rows) < 2:
        sys.exit("Need at least 2 chunks. Run: python ingest_pdf.py resume.pdf")

    chunks = np.array([json.loads(r["embedding"]) for r in rows])
    q_vecs = np.array(list(embedder.embed(questions)))

    # Cosine similarity of every question with every chunk
    unit = lambda m: m / np.linalg.norm(m, axis=1, keepdims=True)
    scores = unit(q_vecs) @ unit(chunks).T

    # PCA: find the 2 directions in which the chunks differ most, and draw on those
    mean = chunks.mean(axis=0)
    axes = np.linalg.svd(chunks - mean, full_matrices=False)[2][:2]
    chunk_xy = (chunks - mean) @ axes.T
    q_xy = (q_vecs - mean) @ axes.T

    data = {
        "threshold": MIN_SIMILARITY,
        "topK": TOP_K,
        "chunks": [
            {"label": f"p{r['page']}c{r['chunk_index']}", "text": r["content"], "xy": xy.tolist()}
            for r, xy in zip(rows, chunk_xy)
        ],
        "questions": [
            {"text": q, "xy": xy.tolist(), "scores": s.tolist()}
            for q, xy, s in zip(questions, q_xy, scores)
        ],
    }
    # "<" is escaped so text from the PDF can't close the <script> tag
    safe_json = json.dumps(data).replace("<", "\\u003c")
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(PAGE.replace("__DATA__", safe_json), encoding="utf-8")
    print(f"Open {OUTPUT}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:] or QUESTIONS))
