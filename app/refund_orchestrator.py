from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from app.adapters.rails import InMemoryLedgerSink, deterministic_idempotency_key
from app.contracts import DelegatedScope
from app.guardrail_middleware import GuardrailMiddleware
from app.ports import PaymentRailPort, RailResult


@dataclass(frozen=True)
class RefundOutcome:
    status: str
    idempotency_key: str
    rail_result: Optional[RailResult]
    ledger_entries_recorded: int


def execute_guarded_refund(
    *,
    middleware: GuardrailMiddleware,
    rail: PaymentRailPort,
    ledger: InMemoryLedgerSink,
    scope: DelegatedScope,
    tenant_id: str,
    order_id: str,
    amount_cents: int,
    currency: str = "USD",
    hitl_approved: bool = False,
    now_epoch: Optional[int] = None,
    max_status_polls: int = 2,
) -> RefundOutcome:
    idem_key = deterministic_idempotency_key(
        tenant_id=tenant_id,
        order_id=order_id,
        action="issue_refund",
        amount_cents=amount_cents,
        currency=currency,
    )

    def _call_rail() -> Dict[str, Any]:
        res = rail.issue_refund(
            tenant_id=tenant_id,
            order_id=order_id,
            amount_cents=amount_cents,
            currency=currency,
            idempotency_key=idem_key,
            metadata={"jti": scope.jti, "agent_node": scope.agent_node},
        )
        # Reconcile timeout via idempotent replay
        if not res.ok and res.retryable:
            for _ in range(max_status_polls):
                retry_res = rail.issue_refund(
                    tenant_id=tenant_id,
                    order_id=order_id,
                    amount_cents=amount_cents,
                    currency=currency,
                    idempotency_key=idem_key,
                    metadata={"jti": scope.jti, "agent_node": scope.agent_node, "reconcile": True},
                )
                if retry_res.ok:
                    res = retry_res
                    break

        entries = [
            {
                "account_type": "refund_contra",
                "order_id": order_id,
                "amount_cents": -amount_cents,
                "entry_kind": "refund_debit",
                "external_txn_id": res.external_txn_id,
                "idempotency_key": idem_key,
            },
            {
                "account_type": "customer_receivable",
                "order_id": order_id,
                "amount_cents": amount_cents,
                "entry_kind": "refund_credit",
                "external_txn_id": res.external_txn_id,
                "idempotency_key": idem_key,
            },
        ]
        ledger.record_entries(tenant_id=tenant_id, entries=entries)
        return {"rail_result": res, "ledger_entries_recorded": len(entries)}

    payload = middleware.execute_tool(
        scope=scope,
        tool_name="issue_refund",
        order_id=order_id,
        amount_cents=amount_cents,
        handler=_call_rail,
        hitl_approved=hitl_approved,
        now_epoch=now_epoch,
    )
    rail_res: RailResult = payload["rail_result"]
    return RefundOutcome(
        status=rail_res.status,
        idempotency_key=idem_key,
        rail_result=rail_res,
        ledger_entries_recorded=payload["ledger_entries_recorded"],
    )
