from fastapi.testclient import TestClient
from app.server import app
client = TestClient(app)
def test_health():
    assert client.get("/health").json() == {"status": "ok"}
def test_evaluate_allow():
    r = client.post("/v1/guardrail/evaluate", json={"sub":"u1","jti":"j1","expires_at_epoch":2000000000})
    assert r.status_code == 200 and r.json()["allowed"] is True
def test_evaluate_block_amount():
    r = client.post("/v1/guardrail/evaluate", json={"sub":"u1","jti":"j2","expires_at_epoch":2000000000,"amount_cents":5000})
    assert r.json()["allowed"] is False and r.json()["code"] == "AMOUNT_EXCEEDS_CAP"
