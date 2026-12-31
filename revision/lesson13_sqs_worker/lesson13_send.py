# File ని save చేసి, number మాత్రమే queue లో పెడుతుంది. Production లో files folder బదులు S3.
import json
from pathlib import Path
import boto3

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


Path("files").mkdir(exist_ok=True)
Path("files/42.txt").write_text(
    "Refunds are issued within 7 days.\nSupport is open from 9 AM to 9 PM.\nKeep the original box."
)
# Waiter
sqs.send_message(QueueUrl=queue_url, MessageBody=json.dumps({"document_id": 42}))
print("Status: processing")
