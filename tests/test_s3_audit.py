from app.s3_audit import S3AuditExporter


class FakeS3:
    def __init__(self):
        self.calls = []

    def put_object(self, **kwargs):
        self.calls.append(kwargs)
        return {"ETag": "fake"}


def test_s3_audit_export_jsonl():
    fake = FakeS3()
    out = S3AuditExporter("oboshield-test", client=fake).export_audit(
        [{"tenant_id": "tenant-a", "decision": "allow"}]
    )
    assert out == {"bucket": "oboshield-test", "key": "audit/export.jsonl", "records": 1}
    assert fake.calls[0]["Bucket"] == "oboshield-test"
    assert b'"decision": "allow"' in fake.calls[0]["Body"]
