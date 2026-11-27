import httpx
from fastembed import TextEmbedding

OS_URL = "http://localhost:9200"
INDEX = "doc_chunks"
PIPELINE = "hybrid-pipeline"
TOP_K = 3

model = TextEmbedding()
http = httpx.Client(base_url=OS_URL, timeout=60)
NO_VECTOR = {"excludes": ["embedding"]}         # don't print 384 numbers

def keyword_search(q: str):
    body = {"size": TOP_K, "_source": NO_VECTOR,
            "query": {"match": {"content": q}}}
    
    return http.post(f"/{INDEX}/_search", json=body).json()["hits"]["hits"]

def semantic_search(vec: list[float]):
    body = {"size": TOP_K, "_source": NO_VECTOR,
            "query": {"knn": {"embedding": {"vector": vec, "k": TOP_K}}}}
    return http.post(f"/{INDEX}/_search", json=body).json()["hits"]["hits"]


def hybrid_search(q: str, vec: list[float]):
    body = {"size": TOP_K, "_source": NO_VECTOR,
            "query": {"hybrid": {"queries": [
                {"match": {"content": q}},
                {"knn": {"embedding": {"vector": vec, "k": 10}}},
            ]}}}
    r = http.post(f"/{INDEX}/_search", params={"search_pipeline": PIPELINE}, json=body)
    return r.json()["hits"]["hits"]

def show(title: str, hits):
    print(f"\n  {title}")
    if not hits:
        print("    (nothing)")
    for h in hits:
        s = h["_source"]
        print(f"    {h['_score']:.3f}  [page {s['page']}, chunk {s['chunk_index']}]  {s['content'][:70]}...")

while True:
    q = input("\nAsk (or 'exit'): ")
    if q == "exit":
        break
    vec = [float(x) for x in list(model.embed([q]))[0]]
    show("KEYWORD (BM25)", keyword_search(q))
    show("SEMANTIC (vectors)", semantic_search(vec))
    show("HYBRID (both)", hybrid_search(q, vec))
