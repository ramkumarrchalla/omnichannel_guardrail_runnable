import time
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from app.config_maps import map_configured, response_configured, validate_config
from app.decision import Decision
from app.mappers import filter_mcp_response
from app.server import app
from app.sqs_outbox import SQSOutboxPublisher

EXP = int(time.time()) + 3600


def test_decision_strict_extra_forbidden():
    assert Decision(allowed=True, reason="ok").allowed
    with pytest.raises(ValidationError):
        Decision(allowed=True, reason="ok", secret="x")


def test_config_map_and_response():
    out = map_configured("customer_c_v1",
                         {"customer_id": "u9", "operation": "refund",
                          "purchase_id": "o9", "total": 6.5},
                         tenant_id="tenant-a", jti="c1", expires_at_epoch=EXP)
    assert out["amount_cents"] == 650 and out["sub"] == "u9"
    resp = response_configured("customer_c_v1",
                               {"allowed": False, "requires_hitl": True,
                                "reason": "HITL", "correlation_id": "r1",
                                "code": "HITL_REQUIRED"})
    assert resp == {"status": "hitl", "message": "HITL",
                    "reference": "r1", "code": "HITL_REQUIRED"}
    with pytest.raises(ValueError):
        validate_config({"x": {"request": {"sub": "a", "tool": "b",
                                           "order_id": "c", "evil": "d",
                                           "amount_cents": "e"},
                               "response": {}}})


def test_mcp_filter_allowlist():
    out = filter_mcp_response({"refund_id": "re_1", "status": "ok",
                               "token": "secret", "email": "a@b.c"})
    assert out == {"refund_id": "re_1", "status": "ok"}
    with pytest.raises(ValueError):
        filter_mcp_response({}, include=["token"])


def test_shadow_mode_logs_decision_but_allows():
    client = TestClient(app)
    r = client.post("/v1/guardrail/evaluate", json={
        "sub": "u1", "tenant_id": "tenant-a", "jti": "shadow-1",
        "expires_at_epoch": EXP, "amount_cents": 600,
        "mode": "shadow"})
    assert r.status_code == 200
    assert r.json()["allowed"] is True
    assert r.json()["shadow_decision"] == "hitl"


def test_sqs_outbox_publisher_fake():
    class Fake:
        def send_message(self, QueueUrl, MessageBody):
            assert "guardrail.evaluated" in MessageBody
            return {"MessageId": "m1"}
    pub = SQSOutboxPublisher(queue_url="q", client=Fake())
    assert pub.publish({"event_type": "guardrail.evaluated"})["message_id"] == "m1"


def test_configured_mapper_endpoint():
    client = TestClient(app)
    r = client.post("/v1/guardrail/evaluate-mapped", json={
        "mapper": "customer_c_v1", "response_format": "customer_c_v1",
        "tenant_id": "tenant-a", "jti": "config-map-1",
        "expires_at_epoch": EXP,
        "payload": {"customer_id": "u9", "operation": "refund",
                    "purchase_id": "ord-1", "total": 4}})
    assert r.status_code == 200 and r.json()["status"] == "allow"
