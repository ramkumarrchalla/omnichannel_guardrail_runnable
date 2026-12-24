from fastapi.testclient import TestClient
from app.server import app
def test_metrics():
    c=TestClient(app); c.post("/v1/guardrail/evaluate",json={"sub":"u1","jti":"metrics-1","expires_at_epoch":2000000000,"amount_cents":100})
    m=c.get("/metrics").json(); assert m["evaluations"]>=1 and "avg_latency_ms" in m and "hitl_rate" in m
