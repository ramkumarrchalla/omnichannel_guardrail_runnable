from __future__ import annotations

import hashlib
from typing import Any, Dict, Optional

from app.ports import RailResult


def deterministic_idempotency_key(
    *,
    tenant_id: str,
    order_id: str,
    action: str,
    amount_cents: int,
    currency: str,
) -> str:
    raw = f"{tenant_id}|{order_id}|{action}|{amount_cents}|{currency.upper()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


class SimulatedStripeMCPRailAdapter:
    """Deterministic in-memory Stripe MCP-style PaymentRailPort with timeout & idempotency simulation."""

    def __init__(self, *, fail_times_before_success: int = 0) -> None:
        self.fail_remaining = fail_times_before_success
        self._by_idem_key: Dict[str, RailResult] = {}
        self._by_ext_id: Dict[str, RailResult] = {}
        self.calls: int = 0

    def issue_refund(
        self,
        *,
        tenant_id: str,
        order_id: str,
        amount_cents: int,
        currency: str,
        idempotency_key: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> RailResult:
        self.calls += 1
        if idempotency_key in self._by_idem_key:
            return self._by_idem_key[idempotency_key]

        if self.fail_remaining > 0:
            self.fail_remaining -= 1
            return RailResult(
                ok=False,
                status="timeout",
                external_txn_id=None,
                raw_code="MCP_TIMEOUT",
                retryable=True,
            )

        ext_id = f"re_sim_{hashlib.sha256(idempotency_key.encode()).hexdigest()[:12]}"
        res = RailResult(ok=True, status="succeeded", external_txn_id=ext_id, raw_code="OK", retryable=False)
        self._by_idem_key[idempotency_key] = res
        self._by_ext_id[ext_id] = res
        return res

    def get_transaction_status(self, *, tenant_id: str, external_txn_id: str) -> RailResult:
        if external_txn_id in self._by_ext_id:
            return self._by_ext_id[external_txn_id]
        return RailResult(ok=False, status="not_found", external_txn_id=external_txn_id, retryable=True)


class InMemoryLedgerSink:
    def __init__(self) -> None:
        self.entries: list[Dict[str, Any]] = []

    def record_entries(self, *, tenant_id: str, entries: list[Dict[str, Any]]) -> None:
        for e in entries:
            self.entries.append({"tenant_id": tenant_id, **e})
