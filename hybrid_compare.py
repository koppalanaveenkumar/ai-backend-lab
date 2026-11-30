import httpx
from fastembed import TextEmbedding

OS_URL = "http://localhost:9200"
INDEX = "doc_chunks"
MINMAX_PIPELINE = "hybrid-pipeline"      # created in Lesson 10
RRF_PIPELINE = "rrf-pipeline"            # we create it below
RANK_CONSTANT = 60

model = TextEmbedding()
http = httpx.Client(base_url=OS_URL, timeout=60)
NO_VECTOR = {"excludes": ["embedding"]}

# 1. Create the RRF pipeline (rank-based, no weights to tune)
http.put(f"/_search/pipeline/{RRF_PIPELINE}", json={
    "description": "Hybrid with reciprocal rank fusion",
    "phase_results_processors": [{
        "score-ranker-processor": {
            "combination": {"technique": "rrf", "rank_constant": RANK_CONSTANT}
        }
    }],
}).raise_for_status()

def search(body: dict, pipeline: str | None = None):
    params = {"search_pipeline": pipeline} if pipeline else None
    r = http.post(f"/{INDEX}/_search", params=params, json=body)
    r.raise_for_status()
    return r.json()["hits"]["hits"]

def label(hit) -> str:
    s = hit["_source"]
    return f"p{s['page']}c{s['chunk_index']}"   # e.g. p2c0 = page 2, chunk 0

def manual_rrf(keyword_hits, semantic_hits, k: int = RANK_CONSTANT):
    """Our own RRF: each list gives 1/(k + rank) points."""
    points = {}
    for hits in (keyword_hits, semantic_hits):
        for rank, h in enumerate(hits, start=1):
            points[label(h)] = points.get(label(h), 0) + 1 / (k + rank)
    return sorted(points.items(), key=lambda x: x[1], reverse=True)

while True:
    q = input("\nAsk (or 'exit'): ")
    if q == "exit":
        break
    vec = [float(x) for x in list(model.embed([q]))[0]]
    match_q = {"match": {"content": q}}
    knn_q = {"knn": {"embedding": {"vector": vec, "k": 10}}}

    keyword = search({"size": 10, "_source": NO_VECTOR, "query": match_q})
    semantic = search({"size": 10, "_source": NO_VECTOR, "query": knn_q})
    hybrid_body = {"size": 3, "_source": NO_VECTOR,
                   "query": {"hybrid": {"queries": [match_q, knn_q]}}}
    minmax = search(hybrid_body, MINMAX_PIPELINE)
    rrf_os = search(hybrid_body, RRF_PIPELINE)

    print("  Keyword ranks :", [label(h) for h in keyword] or "(no matches)")
    print("  Semantic ranks:", [label(h) for h in semantic])
    print("  MIN-MAX top 3 :", [(label(h), round(h["_score"], 3)) for h in minmax])
    print("  RRF (ours)    :", [(d, round(s, 4)) for d, s in manual_rrf(keyword, semantic)[:3]])
    print("  RRF (OpenSearch):", [(label(h), round(h["_score"], 4)) for h in rrf_os])