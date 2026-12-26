"""Input transformers: customer schema -> canonical guardrail request.

Customers keep their own field names/units; guardrail logic and evals
stay on one canonical contract. Unknown/missing fields fail closed
(ValueError) - never guess amount, tool, subject, or order.
"""
from __future__ import annotations

TOOL_ALIASES = {
    "refund": "issue_refund",
    "payments.refund": "issue_refund",
    "issue_refund": "issue_refund",
    "payout": "payout",
}


def _tool(raw):
    tool = TOOL_ALIASES.get(str(raw).strip().lower())
    if not tool:
        raise ValueError(f"unknown tool/action: {raw!r}")
    return tool


def _require(payload, *fields):
    missing = [f for f in fields if payload.get(f) is None]
    if missing:
        raise ValueError(f"missing required fields: {missing}")


def map_customer_a(payload, *, tenant_id, jti, expires_at_epoch):
    """{user_id, action, amt_usd, order} dollars -> cents."""
    _require(payload, "user_id", "action", "amt_usd", "order")
    tool = _tool(payload["action"])
    return {
        "sub": str(payload["user_id"]), "tenant_id": tenant_id,
        "tool_name": tool, "allowed_tools": [tool],
        "order_id": str(payload["order"]),
        "scope_order_id": str(payload["order"]),
        "amount_cents": int(round(float(payload["amt_usd"]) * 100)),
        "max_amount_cents": int(payload.get("cap_cents", 1000)),
        "jti": jti, "expires_at_epoch": expires_at_epoch,
        "requires_hitl": bool(payload.get("requires_hitl", False)),
    }


def map_customer_b(payload, *, tenant_id, jti, expires_at_epoch):
    """{principal, tool, amount_cents, resource_id} already cents."""
    _require(payload, "principal", "tool", "amount_cents", "resource_id")
    tool = _tool(payload["tool"])
    return {
        "sub": str(payload["principal"]), "tenant_id": tenant_id,
        "tool_name": tool, "allowed_tools": [tool],
        "order_id": str(payload["resource_id"]),
        "scope_order_id": str(payload["resource_id"]),
        "amount_cents": int(payload["amount_cents"]),
        "max_amount_cents": int(payload.get("max_amount_cents", 1000)),
        "jti": jti, "expires_at_epoch": expires_at_epoch,
        "requires_hitl": bool(payload.get("requires_hitl", False)),
    }


MAPPERS = {"customer_a_v1": map_customer_a, "customer_b_v1": map_customer_b}


def map_input(mapper_name, payload, *, tenant_id, jti, expires_at_epoch):
    fn = MAPPERS.get(mapper_name)
    if fn is None:
        raise ValueError(f"unknown mapper: {mapper_name!r}; known={sorted(MAPPERS)}")
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    return fn(payload, tenant_id=tenant_id, jti=jti,
              expires_at_epoch=expires_at_epoch)


def _status(result):
    if result.get("requires_hitl"):
        return "hitl"
    return "allow" if result.get("allowed") else "block"


def response_customer_a(result):
    """Canonical decision -> customer A: {status, reason, ref}."""
    return {"status": _status(result), "reason": result.get("reason"),
            "ref": result.get("correlation_id"),
            "hitl_id": result.get("hitl_id")}


def response_customer_b(result):
    """Canonical decision -> customer B: {decision, code, trace_id}."""
    return {"decision": _status(result).upper(),
            "code": result.get("code"),
            "trace_id": result.get("correlation_id"),
            "review_id": result.get("hitl_id")}


RESPONSE_TRANSFORMERS = {
    "customer_a_v1": response_customer_a,
    "customer_b_v1": response_customer_b,
    "canonical": lambda r: r,
}


def transform_response(name, result):
    fn = RESPONSE_TRANSFORMERS.get(name or "canonical")
    if fn is None:
        raise ValueError(
            f"unknown response transformer: {name!r}; "
            f"known={sorted(RESPONSE_TRANSFORMERS)}")
    return fn(result)


def _first(payload, *names):
    for n in names:
        if payload.get(n) is not None:
            return payload[n]
    return None


def map_auto(payload, *, tenant_id, jti, expires_at_epoch):
    """Simple default: common field names, no customer config needed.
    Amount: amount_cents wins; else amount/amt_usd treated as dollars."""
    sub = _first(payload, "sub", "user_id", "principal", "user")
    tool_raw = _first(payload, "tool", "action", "tool_name")
    order = _first(payload, "order_id", "order", "resource_id", "resource")
    if sub is None or tool_raw is None or order is None:
        raise ValueError("missing user/tool/order (common names accepted)")
    if payload.get("amount_cents") is not None:
        amount_cents = int(payload["amount_cents"])
    elif _first(payload, "amount", "amt_usd", "amt") is not None:
        amount_cents = int(round(float(
            _first(payload, "amount", "amt_usd", "amt")) * 100))
    else:
        raise ValueError("missing amount_cents or amount/amt_usd")
    tool = _tool(tool_raw)
    return {
        "sub": str(sub), "tenant_id": tenant_id, "tool_name": tool,
        "allowed_tools": [tool], "order_id": str(order),
        "scope_order_id": str(order), "amount_cents": amount_cents,
        "max_amount_cents": int(payload.get("max_amount_cents", 1000)),
        "jti": jti, "expires_at_epoch": expires_at_epoch,
        "requires_hitl": bool(payload.get("requires_hitl", False)),
    }


MAPPERS["auto"] = map_auto


def response_simple(result):
    """Default customer response: status, reason, ref only."""
    return {"status": _status(result), "reason": result.get("reason"),
            "ref": result.get("correlation_id")}


RESPONSE_TRANSFORMERS["simple"] = response_simple


MCP_ALLOWED_FIELDS = {"refund_id", "status", "amount_cents", "currency",
                      "provider", "payment_id"}
MCP_BLOCKED = {"token", "secret", "password", "api_key", "card_number"}


def filter_mcp_response(payload, include=None):
    """Allowlist MCP/payment fields; secrets/PII never pass through."""
    wanted = MCP_ALLOWED_FIELDS if include is None else set(include)
    if wanted & MCP_BLOCKED:
        raise ValueError("blocked MCP fields requested")
    return {k: payload[k] for k in wanted if k in payload}
