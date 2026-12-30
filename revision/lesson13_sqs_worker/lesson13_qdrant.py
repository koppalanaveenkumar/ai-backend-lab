import uuid
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("BAAI/bge-small-en-v1.5")
db = QdrantClient(url="http://localhost:6333")

if not db.collection_exists("documents"):
    db.create_collection(
        "documents", vectors_config=VectorParams(size=384, distance=Distance.COSINE)
    )  # size=384 అంటే BGE-small ఇచ్చే numbers.


chunks = [
    "Refunds are issued for damaged items within 7 days of delivery.",
    "Our support team is available from 9 AM to 9 PM.",
    "The X200 charger supports 65 watt fast charging.",
]


def save():
    points = []
    for i in range(len(chunks)):
        point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, "policy-" + str(i)))
        vector = model.encode(chunks[i], normalize_embeddings=True).tolist()
        points.append(
            PointStruct(id=point_id, vector=vector, payload={"text": chunks[i]})
        )
    db.upsert("documents", points=points)
    print("Total points:", db.count("documents").count)


save()
save()


vector = model.encode("When can I call you?", normalize_embeddings=True).tolist()
for point in db.query_points("documents", query=vector, limit=2).points:
    print(point.score, point.payload["text"])
