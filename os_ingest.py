import sys
import httpx
from fastembed import TextEmbedding
from chunk_demo import read_pdf, chunk_text

OS_URL = "http://localhost:9200"
INDEX = "doc_chunks"
PIPELINE = "hybrid-pipeline"


def main(path: str):
    model = TextEmbedding()
    http = httpx.Client(base_url=OS_URL, timeout=60)

    # 1. Fresh index: a text field for BM25 + a vector field for semantic search
    http.delete(f"/{INDEX}")  # remove old index (ok if missing)
    r = http.put(
        f"/{INDEX}",
        json={
            "settings": {"index.knn": True},  # turn on vector search
            "mappings": {
                "properties": {
                    "source": {"type": "keyword"},
                    "page": {"type": "integer"},
                    "chunk_index": {"type": "integer"},
                    "content": {"type": "text"},  # BM25 keyword search uses this
                    "embedding": {  # semantic search uses this
                        "type": "knn_vector",
                        "dimension": 384,
                        "method": {
                            "name": "hnsw",
                            "space_type": "cosinesimil",
                            "engine": "lucene",
                        },
                    },
                }
            },
        },
    )
    r.raise_for_status()

    # 2. Search pipeline: normalise both scores to 0-1, then 30% keyword + 70% semantic
    r = http.put(
        f"/_search/pipeline/{PIPELINE}",
        json={
            "description": "Hybrid: BM25 + vector",
            "phase_results_processors": [
                {
                    "normalization-processor": {
                        "normalization": {"technique": "min_max"},
                        "combination": {
                            "technique": "arithmetic_mean",
                            "parameters": {
                                "weights": [0.3, 0.7]
                            },  # [keyword, semantic]
                        },
                    }
                }
            ],
        },
    )
    r.raise_for_status()

    # 3. Read + chunk the PDF (same as Lesson 9)
    records = []
    for p in read_pdf(path):
        for i, chunk in enumerate(chunk_text(p["text"])):
            records.append({"page": p["page"], "chunk_index": i, "content": chunk})
    vectors = list(model.embed(r["content"] for r in records))

    # 4. Store each chunk. A fixed id = no duplicates if re-run (idempotent!)
    for rec, vec in zip(records, vectors):
        doc_id = f"{path}-{rec['page']}-{rec['chunk_index']}"
        http.put(
            f"/{INDEX}/_doc/{doc_id}",
            json={
                "source": path,
                **rec,
                "embedding": [float(x) for x in vec],
            },
        ).raise_for_status()

    http.post(f"/{INDEX}/_refresh")  # make documents searchable now
    count = http.get(f"/{INDEX}/_count").json()["count"]
    print(f"{path}: {count} chunks indexed in OpenSearch")


main(sys.argv[1])
