from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Protocol


@dataclass(frozen=True)
class RailResult:
    ok: bool
    status: str
    external_txn_id: Optional[str] = None
    raw_code: Optional[str] = None
    retryable: bool = False


class PaymentRailPort(Protocol):
    def issue_refund(
        self,
        *,
        tenant_id: str,
        order_id: str,
        amount_cents: int,
        currency: str,
        idempotency_key: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> RailResult: ...

    def get_transaction_status(self, *, tenant_id: str, external_txn_id: str) -> RailResult: ...


class LedgerSinkPort(Protocol):
    def record_entries(self, *, tenant_id: str, entries: List[Dict[str, Any]]) -> None: ...


class PolicyEnginePort(Protocol):
    def evaluate(self, *, context: Dict[str, Any]) -> Dict[str, Any]: ...
