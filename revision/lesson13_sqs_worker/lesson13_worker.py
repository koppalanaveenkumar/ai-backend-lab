import json, sys, uuid
from pathlib import Path
import boto3
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("BAAI/bge-small-en-v1.5")
db = QdrantClient(url="http://localhost:6333")
if not db.collection_exists("worker_docs"):
    db.create_collection(
        "worker_docs", vectors_config=VectorParams(size=384, distance=Distance.COSINE)
    )

sqs = boto3.client(
    "sqs",
    endpoint_url="http://localhost:9324",
    region_name="us-east-1",
    aws_access_key_id="local",
    aws_secret_access_key="local",
)

queue_url = sqs.create_queue(
    QueueName="documents", Attributes={"VisibilityTimeout": "10"}
)["QueueUrl"]


def process(document_id: int):
    chunks = Path("files/" + str(document_id) + ".txt").read_text().splitlines()
    points = []
    for i in range(len(chunks)):
        point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, str(document_id) + "-" + str(i)))
        vector = model.encode(chunks[i], normalize_embeddings=True).tolist()
        points.append(
            PointStruct(
                id=point_id,
                vector=vector,
                payload={"document_id": document_id, "chunk": i, "text": chunks[i]},
            )
        )
    db.upsert("worker_docs", points=points)
    print("Saved. Total points:", db.count("worker_docs").count)


print("Worker started, press Ctrl+C to stop")
while True:
    reply = sqs.receive_message(QueueUrl=queue_url, WaitTimeSeconds=5)
    for message in reply.get("Messages", []):
        document_id = json.loads(message["Body"])["document_id"]
        print("Working on document:", document_id)
        process(document_id)
        if "crash" in sys.argv:
            sys.exit("Crashed before delete!")
        sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=message["ReceiptHandle"])
        print("Done, slip deleted")

"""
I crashed my worker after saving but before deleting the message. 
The message came back, the second run processed it again, and the count stayed at three. 
So no work was lost and nothing was duplicated.
"""
