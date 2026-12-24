import os, pytest, urllib.request, json
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="real Postgres integration only when DATABASE_URL set")
def test_postgres_roundtrip():
    from app.postgres_store import PostgresStore
    s=PostgresStore()
    assert s.consume_jti("tenant-a","integration-jti-1") in (True,False)
    s.record_audit({"tenant_id":"tenant-a","event":"integration"})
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
