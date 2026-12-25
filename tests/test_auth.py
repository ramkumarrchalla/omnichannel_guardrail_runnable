from fastapi.testclient import TestClient
from app.auth import mint_dev_token
from app.server import app
client=TestClient(app)
def payload(): return {"sub":"u1","jti":"j-auth","expires_at_epoch":2000000000,"tenant_id":"tenant-a"}
def test_valid_token_tenant_ok(monkeypatch):
    monkeypatch.delenv("OIDC_ISSUER", raising=False)
    r=client.post("/v1/guardrail/evaluate",json=payload(),headers={"Authorization":f"Bearer {mint_dev_token()}"}); assert r.status_code==200
def test_tenant_mismatch_blocked(monkeypatch):
    monkeypatch.delenv("OIDC_ISSUER", raising=False)
    r=client.post("/v1/guardrail/evaluate",json=payload(),headers={"Authorization":f"Bearer {mint_dev_token(tenant_id='tenant-b')}"}); assert r.status_code==403
def test_bad_token_401(monkeypatch):
    monkeypatch.delenv("OIDC_ISSUER", raising=False)
    r=client.post("/v1/guardrail/evaluate",json=payload(),headers={"Authorization":"Bearer bad"}); assert r.status_code==401
