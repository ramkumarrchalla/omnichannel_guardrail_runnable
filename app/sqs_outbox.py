"""SQS outbox publisher adapter. Injectable client, lazy boto3."""
import json
import os


class SQSOutboxPublisher:
    def __init__(self, queue_url=None, client=None):
        self.queue_url = queue_url or os.getenv("SQS_QUEUE_URL")
        self.client = client

    def _client(self):
        if self.client is None:
            import boto3
            self.client = boto3.client(
                "sqs", endpoint_url=os.getenv("LOCALSTACK_ENDPOINT") or None,
                region_name=os.getenv("AWS_REGION", "us-east-1"),
                aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID", "test"),
                aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY", "test"))
        return self.client

    def publish(self, event):
        if not self.queue_url:
            raise ValueError("SQS_QUEUE_URL required")
        r = self._client().send_message(
            QueueUrl=self.queue_url,
            MessageBody=json.dumps(event, sort_keys=True))
        return {"message_id": r.get("MessageId"), "queue_url": self.queue_url}
