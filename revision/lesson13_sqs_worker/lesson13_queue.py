import json
import time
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


def take():
    reply = sqs.receive_message(
        QueueUrl=queue_url, AttributeNames=["ApproximateReceiveCount"]
    )
    messages = reply.get("Messages", [])
    if len(messages) == 0:
        print("Queue looks empty")
        return None
    message = messages[0]
    print(
        "Got:",
        message["Body"],
        "| times taken:",
        message["Attributes"]["ApproximateReceiveCount"],
    )
    return message


sqs.send_message(QueueUrl=queue_url, MessageBody=json.dumps({"document_id": 42}))
print("Message sent")
print("1. Cook takes the slip")
take()

print("2. Another cook looks right away")
take()

print("3. Wait 11 seconds")
time.sleep(11)
message = take()

print("4. Work done delete the slip")
sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=message["ReceiptHandle"])
time.sleep(11)
take()
