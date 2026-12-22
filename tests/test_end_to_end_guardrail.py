import pytest

from app.adapters.mock_iam import MockDevIAMAdapter
from app.adapters.rails import InMemoryLedgerSink, SimulatedStripeMCPRailAdapter
from app.contracts import AuthzErrorCode, MCPToolError, Principal, Role
from app.guardrail_middleware import GuardrailMiddleware
from app.refund_orchestrator import execute_guarded_refund
from app.replay_store import SQLiteReplayStore


def test_timeout_reconciliation_and_replay_protection():
    iam = MockDevIAMAdapter({"tenant_id": "t1"})
    principal = Principal(sub="u1", role=Role.SUPPORT_AGENT, tenant_id="t1")
    store = SQLiteReplayStore(":memory:")
    rail = SimulatedStripeMCPRailAdapter(fail_times_before_success=1)
    ledger = InMemoryLedgerSink()
    audits = []
    mw = GuardrailMiddleware(mode="enforce", replay_store=store, audit_sink=audits.append)

    scope = iam.mint_delegated_scope(
        principal, "refund_agent", "issue_refund", order_id="ord-7", max_amount_cents=3000, requires_hitl=True
    )
    outcome = execute_guarded_refund(
        middleware=mw,
        rail=rail,
        ledger=ledger,
        scope=scope,
        tenant_id="t1",
        order_id="ord-7",
        amount_cents=1200,
        hitl_approved=True,
    )
    assert outcome.status == "succeeded"
    assert outcome.ledger_entries_recorded == 2
    assert len(ledger.entries) == 2
    assert sum(e["amount_cents"] for e in ledger.entries) == 0

    # Replaying the same JTI must fail closed
    with pytest.raises(MCPToolError) as exc:
        execute_guarded_refund(
            middleware=mw,
            rail=rail,
            ledger=ledger,
            scope=scope,
            tenant_id="t1",
            order_id="ord-7",
            amount_cents=1200,
            hitl_approved=True,
        )
    assert exc.value.code == AuthzErrorCode.REPLAYED_JTI
    store.close()
