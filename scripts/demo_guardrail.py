from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.adapters.mock_iam import MockDevIAMAdapter
from app.adapters.rails import InMemoryLedgerSink, SimulatedStripeMCPRailAdapter
from app.contracts import MCPToolError, Principal, Role, build_iam_adapter, register_iam_adapter
from app.guardrail_middleware import GuardrailMiddleware
from app.refund_orchestrator import execute_guarded_refund
from app.replay_store import SQLiteReplayStore


def main() -> None:
    register_iam_adapter("mock_dev", lambda cfg: MockDevIAMAdapter(cfg))
    iam = build_iam_adapter("mock_dev", {"tenant_id": "tenant-demo"})
    principal = Principal(sub="agent-ops-1", role=Role.SUPPORT_AGENT, tenant_id="tenant-demo")

    audit_log = []
    replay_store = SQLiteReplayStore(":memory:")
    rail = SimulatedStripeMCPRailAdapter(fail_times_before_success=1)
    ledger = InMemoryLedgerSink()
    mw = GuardrailMiddleware(mode="enforce", replay_store=replay_store, audit_sink=audit_log.append)

    # 1. Blocked: amount exceeds cap
    over_cap_scope = iam.mint_delegated_scope(
        principal, "refund_agent", "issue_refund", order_id="ord-101", max_amount_cents=2000, requires_hitl=True
    )
    try:
        execute_guarded_refund(
            middleware=mw,
            rail=rail,
            ledger=ledger,
            scope=over_cap_scope,
            tenant_id="tenant-demo",
            order_id="ord-101",
            amount_cents=5000,
            hitl_approved=True,
        )
    except MCPToolError as exc:
        print(f"[BLOCKED] code={exc.code.value} reason={exc.message}")

    # 2. Allowed + Timeout Reconciled via Idempotency
    valid_scope = iam.mint_delegated_scope(
        principal, "refund_agent", "issue_refund", order_id="ord-101", max_amount_cents=5000, requires_hitl=True
    )
    outcome = execute_guarded_refund(
        middleware=mw,
        rail=rail,
        ledger=ledger,
        scope=valid_scope,
        tenant_id="tenant-demo",
        order_id="ord-101",
        amount_cents=1500,
        hitl_approved=True,
    )
    print(
        "[REFUNDED]",
        json.dumps(
            {
                "status": outcome.status,
                "external_txn_id": outcome.rail_result.external_txn_id if outcome.rail_result else None,
                "ledger_entries": len(ledger.entries),
                "audit_events": len(audit_log),
            }
        ),
    )
    replay_store.close()


if __name__ == "__main__":
    main()
