import boto3

from config import SQS_ENDPOINT  # delete the hard-coded SQS_ENDPOINT line

QUEUE_NAME = "doc-ingest"

sqs = boto3.client(
    "sqs",
    endpoint_url=SQS_ENDPOINT,
    region_name="elasticmq",
    aws_access_key_id="local",
    aws_secret_access_key="local",
)


def get_queue_url() -> str:
    # Safe to call many times: returns the existing queue if it's already there
    resp = sqs.create_queue(
        QueueName=QUEUE_NAME,
        Attributes={
            "VisibilityTimeout": "15"
        },  # short, so you can watch retries quickly
    )
    return resp["QueueUrl"]
