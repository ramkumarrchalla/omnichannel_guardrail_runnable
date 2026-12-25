import os, pytest, urllib.request, json
from pathlib import Path
_env=Path(__file__).resolve().parents[1]/".env"
if _env.exists():
    for _line in _env.read_text().splitlines():
        if "=" in _line and not _line.strip().startswith("#"):
            _k,_v=_line.split("=",1); os.environ.setdefault(_k.strip(),_v.strip())
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="real Postgres integration only when DATABASE_URL set")
def test_postgres_roundtrip():
    from app.postgres_store import PostgresStore
    s=PostgresStore()
    assert s.consume_jti("tenant-a","integration-jti-1") in (True,False)
    s.record_audit({"tenant_id":"tenant-a","sub":"integration","tool_name":"integration","event":"integration"})
    s.enqueue_outbox({"tenant_id":"tenant-a","event_type":"integration","payload":{}})
    item=s.enqueue_hitl({"hitl_id":"integration-hitl-1","tenant_id":"tenant-a","tool_name":"issue_refund","amount_cents":600})
    assert item["status"]=="pending"
    assert any(i["hitl_id"]=="integration-hitl-1" for i in s.list_hitl("tenant-a"))
@pytest.mark.skipif(not os.getenv("OIDC_ISSUER"), reason="Keycloak OIDC integration only when OIDC_ISSUER set")
def test_keycloak_discovery():
    url=os.environ["OIDC_ISSUER"].rstrip("/")+"/.well-known/openid-configuration"
    data=json.load(urllib.request.urlopen(url,timeout=5))
    assert data["issuer"]==os.environ["OIDC_ISSUER"].rstrip("/")
    assert "jwks_uri" in data
@pytest.mark.skipif(not os.getenv("LOCALSTACK_ENDPOINT"), reason="LocalStack S3 integration only when LOCALSTACK_ENDPOINT set")
def test_localstack_s3_audit_export():
    from app.s3_audit import S3AuditExporter, make_s3_client
    client = make_s3_client()
    bucket = "oboshield-test"
    try:
        client.create_bucket(Bucket=bucket)
    except Exception:
        pass
    out = S3AuditExporter(bucket, client=client).export_audit(
        [{"tenant_id": "tenant-a", "event": "localstack-integration"}],
        key="audit/integration.jsonl",
    )
    assert out["records"] == 1
    body = client.get_object(Bucket=bucket, Key="audit/integration.jsonl")["Body"].read()
    assert b"localstack-integration" in body
