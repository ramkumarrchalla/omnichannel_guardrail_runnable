from fastapi.testclient import TestClient
from app.server import app, store
client=TestClient(app)
def test_replay_blocked_and_audited():
    body={"sub":"u1","jti":"wire-1","expires_at_epoch":2000000000,"tenant_id":"tenant-a"}
    assert client.post("/v1/guardrail/evaluate",json=body).json()["allowed"] is True
    r=client.post("/v1/guardrail/evaluate",json=body).json(); assert r["allowed"] is False and r["code"]=="REPLAYED_JTI"
    assert len(store.audit)>=2 and len(store.outbox)>=2
