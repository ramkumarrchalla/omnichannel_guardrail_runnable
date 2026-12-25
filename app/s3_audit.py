"""S3 audit export adapter.

Exports audit records as JSON Lines to S3 (or LocalStack locally).
Client is injectable for tests; boto3 is imported lazily so unit tests
and CI do not need AWS credentials.
"""
import json
import os


def make_s3_client():
    import boto3

    return boto3.client(
        "s3",
        endpoint_url=os.getenv("LOCALSTACK_ENDPOINT") or None,
        region_name=os.getenv("AWS_REGION", "us-east-1"),
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID", "test"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY", "test"),
    )


class S3AuditExporter:
    def __init__(self, bucket, client=None):
        self.bucket = bucket
        self.client = client

    def _client(self):
        if self.client is None:
            self.client = make_s3_client()
        return self.client

    def export_audit(self, records, key="audit/export.jsonl"):
        body = "\n".join(json.dumps(r, sort_keys=True) for r in records)
        if body:
            body += "\n"
        self._client().put_object(
            Bucket=self.bucket,
            Key=key,
            Body=body.encode("utf-8"),
            ContentType="application/x-ndjson",
        )
        return {"bucket": self.bucket, "key": key, "records": len(records)}
