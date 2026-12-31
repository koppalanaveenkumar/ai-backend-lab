import json, time, boto3

sqs = boto3.client(
    "sqs",
    endpoint_url="http://localhost:9324",
    region_name="us-east-1",
    aws_access_key_id="local",
    aws_secret_access_key="local",
)

dead_url = sqs.create_queue(QueueName="jobs_dead")["QueueUrl"]
dead_arn = sqs.get_queue_attributes(QueueUrl=dead_url, AttributeNames=["QueueArn"])[
    "Attributes"
]["QueueArn"]
rule = json.dumps({"deadLetterTargetArn": dead_arn, "maxReceiveCount": 3})
jobs_url = sqs.create_queue(
    QueueName="jobs", Attributes={"VisibilityTimeout": "2", "RedrivePolicy": rule}
)["QueueUrl"]


def process(document_id: int):
    if document_id == 99:
        raise ValueError("PDF is broken")


sqs.send_message(QueueUrl=jobs_url, MessageBody=json.dumps({"document_id": 99}))
sqs.send_message(QueueUrl=jobs_url, MessageBody=json.dumps({"document_id": 42}))


for turn in range(12):
    reply = sqs.receive_message(QueueUrl=jobs_url)
    for message in reply.get("Messages", []):
        document_id = json.loads(message["Body"])["document_id"]
        try:
            process(document_id)
            sqs.delete_message(
                QueueUrl=jobs_url, ReceiptHandle=message["ReceiptHandle"]
            )
            print("Done:", document_id)
        except Exception as error:
            print("Failed:", document_id, "|", error)
    time.sleep(1)

reply = sqs.receive_message(QueueUrl=dead_url)
for message in reply.get("Messages", []):
    print("In DLQ:", message["Body"])
