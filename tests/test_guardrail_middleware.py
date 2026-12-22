import pytest
from app.contracts import AuthzErrorCode, DelegatedScope, MCPToolError
from app.guardrail_middleware import GuardrailMiddleware


def test_enforce_mode_blocks_and_audits():
    records = []
    mw = GuardrailMiddleware(mode="enforce", audit_sink=records.append)
    scope = DelegatedScope(
        sub="u1",
        agent_node="refund_agent",
        allowed_tools=["issue_refund"],
        order_id="ord-1",
        max_amount_cents=1000,
        jti="jti-1",
        expires_at_epoch=2_000_000_000,
        requires_hitl=True,
    )
    with pytest.raises(MCPToolError) as exc:
        mw.execute_tool(
            scope=scope,
            tool_name="issue_refund",
            order_id="ord-1",
            amount_cents=500,
            handler=lambda: {"ok": True},
            hitl_approved=False,
            now_epoch=1_900_000_000,
        )
    assert exc.value.code == AuthzErrorCode.HITL_REQUIRED
    assert len(records) == 1
    assert records[0].would_block is True


def test_shadow_mode_allows_with_warning():
    records = []
    mw = GuardrailMiddleware(mode="shadow", audit_sink=records.append)
    scope = DelegatedScope(
        sub="u1",
        agent_node="refund_agent",
        allowed_tools=["issue_refund"],
        order_id="ord-1",
        max_amount_cents=1000,
        jti="jti-2",
        expires_at_epoch=2_000_000_000,
        requires_hitl=True,
    )
    res = mw.execute_tool(
        scope=scope,
        tool_name="issue_refund",
        order_id="ord-1",
        amount_cents=500,
        handler=lambda: {"ok": True},
        hitl_approved=False,
        now_epoch=1_900_000_000,
    )
    assert res["ok"] is True
    assert res["shadow_code"] == AuthzErrorCode.HITL_REQUIRED
    assert records[0].would_block is True
