from fastapi.testclient import TestClient
from app.server import app, store
client=TestClient(app)
def test_hitl_queue_flow():
    store.hitl_queue.clear() if hasattr(store,"hitl_queue") else None
    r=client.post("/v1/guardrail/evaluate",json={"sub":"u1","jti":"hitl-q-1","expires_at_epoch":2000000000,"amount_cents":600,"max_amount_cents":1000})
    assert r.status_code==200, r.text
    data=r.json(); assert data["requires_hitl"] is True and data["hitl_status"]=="pending"
    q=client.get("/v1/hitl/queue",params={"tenant_id":"tenant-a"}).json()["items"]
    assert any(i["hitl_id"]==data["hitl_id"] for i in q)
    d=client.post(f"/v1/hitl/{data['hitl_id']}/decide",json={"approved":True,"reviewer":"ram"})
    assert d.status_code==200 and d.json()["status"]=="approved"
    again=client.post(f"/v1/hitl/{data['hitl_id']}/decide",json={"approved":True,"reviewer":"ram"})
    assert again.status_code==404
