from fastapi.testclient import TestClient
from app.server import app, store
from app.auth import mint_dev_token

client = TestClient(app)

import pytest
@pytest.fixture(autouse=True)
def _dev_auth(monkeypatch):
    # Local .env may set OIDC_ISSUER (Keycloak); these tests use dev JWT.
    monkeypatch.delenv("OIDC_ISSUER", raising=False)
    monkeypatch.delenv("REQUIRE_HITL_AUTH", raising=False)

def _make_hitl(jti):
    r = client.post("/v1/guardrail/evaluate", json={"sub":"u1","jti":jti,"expires_at_epoch":2000000000,"amount_cents":600,"max_amount_cents":1000})
    return r.json()["hitl_id"]

def test_hitl_queue_tenant_scoped_by_token():
    hid = _make_hitl("hitl-auth-1")
    ok = client.get("/v1/hitl/queue", headers={"Authorization": f"Bearer {mint_dev_token(tenant_id='tenant-a')}"})
    assert any(i["hitl_id"] == hid for i in ok.json()["items"])
    other = client.get("/v1/hitl/queue", headers={"Authorization": f"Bearer {mint_dev_token(tenant_id='tenant-b')}"})
    assert not any(i["hitl_id"] == hid for i in other.json()["items"])
    mismatch = client.get("/v1/hitl/queue", params={"tenant_id":"tenant-b"}, headers={"Authorization": f"Bearer {mint_dev_token(tenant_id='tenant-a')}"})
    assert mismatch.status_code == 403

def test_hitl_decide_other_tenant_404():
    hid = _make_hitl("hitl-auth-2")
    r = client.post(f"/v1/hitl/{hid}/decide", json={"approved":True,"reviewer":"x"}, headers={"Authorization": f"Bearer {mint_dev_token(tenant_id='tenant-b')}"})
    assert r.status_code == 404
