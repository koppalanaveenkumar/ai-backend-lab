import math
import numpy as np
from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder

embedder = TextEmbedding()
reranker = TextCrossEncoder(model_name="Xenova/ms-marco-MiniLM-L-6-v2")

def cosine(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

def explore(question: str, texts: dict[str, str]):
    q_vec = list(embedder.embed([question]))[0]
    t_vecs = list(embedder.embed(list(texts.values())))
    r_scores = list(reranker.rerank(question, list(texts.values())))
    print(f"\nQUESTION: {question}")
    print(f"{'version':<14} {'similarity':>10} {'rerank':>8} {'≈ prob':>9}")
    for (name, _), vec, r in zip(texts.items(), t_vecs, r_scores):
        prob = 1 / (1 + math.exp(-r))            # sigmoid: raw score → 0-1
        print(f"{name:<14} {cosine(q_vec, vec):>10.3f} {r:>8.2f} {prob:>9.5%}")

texts = {
    "old chunk": ("Physiotherapy (MPT) – Neuro Physiotherapy Kasturi College of Physiotherapy, "
                  "NTR University | 2026 Bachelor of Physiotherapy (BPT) Kasturi College of "
                  "Physiotherapy, NTR University | 2022 | 69% CLINICAL INTERNSHIP Six-Month "
                  "Clinical Internship. Collected and documented patient histories. Performed "
                  "neurological and functional assessments. Conducted gait assessments."),
    "section chunk": ("EDUCATION Master of Physiotherapy (MPT) – Neuro Physiotherapy Kasturi "
                      "College of Physiotherapy, NTR University | 2026 Bachelor of Physiotherapy "
                      "(BPT) Kasturi College of Physiotherapy, NTR University | 2022 | 69%"),
    "sentence": ("Her education: she completed a Master of Physiotherapy in Neuro "
                 "Physiotherapy in 2026 and a Bachelor of Physiotherapy in 2022, both at "
                 "Kasturi College of Physiotherapy, NTR University."),
    "unrelated": "Developed Node.js microservices for a fintech lending platform with Kafka.",
}

explore("What is her education?", texts)
explore("Where did she study?", texts)
explore("What degrees does she have?", texts)