import time
import pytest
from fastapi.testclient import TestClient
from app.mappers import map_input
from app.server import app

EXP = int(time.time()) + 3600


def test_customer_a_dollars_to_cents():
    out = map_input("customer_a_v1",
                    {"user_id": "u1", "action": "refund", "amt_usd": 6.00,
                     "order": "o9"},
                    tenant_id="tenant-a", jti="j1", expires_at_epoch=EXP)
    assert out["amount_cents"] == 600 and out["tool_name"] == "issue_refund"
    assert out["sub"] == "u1" and out["order_id"] == "o9"


def test_customer_b_cents_passthrough():
    out = map_input("customer_b_v1",
                    {"principal": "u2", "tool": "payments.refund",
                     "amount_cents": 400, "resource_id": "o7"},
                    tenant_id="tenant-a", jti="j2", expires_at_epoch=EXP)
    assert out["amount_cents"] == 400 and out["tool_name"] == "issue_refund"


def test_unknown_tool_and_missing_amount_fail_closed():
    with pytest.raises(ValueError):
        map_input("customer_a_v1",
                  {"user_id": "u1", "action": "wire_money", "amt_usd": 1,
                   "order": "o1"},
                  tenant_id="t", jti="j", expires_at_epoch=EXP)
    with pytest.raises(ValueError):
        map_input("customer_b_v1",
                  {"principal": "u1", "tool": "refund", "resource_id": "o1"},
                  tenant_id="t", jti="j", expires_at_epoch=EXP)
    with pytest.raises(ValueError):
        map_input("nope_v1", {}, tenant_id="t", jti="j", expires_at_epoch=EXP)


def test_mapped_endpoint_evaluates():
    client = TestClient(app)
    r = client.post("/v1/guardrail/evaluate-mapped", json={
        "mapper": "customer_a_v1", "tenant_id": "tenant-a",
        "jti": "mapper-test-jti-1", "expires_at_epoch": EXP,
        "payload": {"user_id": "u1", "action": "refund",
                    "amt_usd": 4.00, "order": "ord-1"}})
    assert r.status_code == 200 and r.json()["status"] == "allow"
    bad = client.post("/v1/guardrail/evaluate-mapped", json={
        "mapper": "customer_a_v1", "tenant_id": "tenant-a",
        "jti": "mapper-test-jti-2", "expires_at_epoch": EXP,
        "payload": {"user_id": "u1", "action": "wire_money",
                    "amt_usd": 4.00, "order": "ord-1"}})
    assert bad.status_code == 422


def test_response_transformers():
    from app.mappers import transform_response
    allow = {"allowed": True, "reason": "Allowed", "code": None,
             "requires_hitl": False, "correlation_id": "c1"}
    hitl = {**allow, "allowed": False, "requires_hitl": True,
            "hitl_id": "h1"}
    assert transform_response("customer_a_v1", allow) == {
        "status": "allow", "reason": "Allowed", "ref": "c1",
        "hitl_id": None}
    assert transform_response("customer_b_v1", hitl)["decision"] == "HITL"
    assert transform_response("customer_b_v1", hitl)["review_id"] == "h1"
    assert transform_response("canonical", allow) is allow
    with pytest.raises(ValueError):
        transform_response("nope", allow)


def test_mapped_endpoint_response_format():
    client = TestClient(app)
    r = client.post("/v1/guardrail/evaluate-mapped", json={
        "mapper": "customer_b_v1", "response_format": "customer_b_v1",
        "tenant_id": "tenant-a", "jti": "mapper-test-jti-3",
        "expires_at_epoch": EXP,
        "payload": {"principal": "u2", "tool": "payments.refund",
                    "amount_cents": 400, "resource_id": "ord-1"}})
    assert r.status_code == 200 and r.json()["decision"] == "ALLOW"
    assert "trace_id" in r.json()


def test_auto_mapper_common_names_and_simple_response():
    client = TestClient(app)
    r = client.post("/v1/guardrail/evaluate-mapped", json={
        "tenant_id": "tenant-a", "jti": "mapper-test-jti-4",
        "expires_at_epoch": EXP,
        "payload": {"user": "u3", "action": "refund", "amount": 4,
                    "order": "ord-1"}})
    assert r.status_code == 200
    assert set(r.json()) == {"status", "reason", "ref"}
    assert r.json()["status"] == "allow"
