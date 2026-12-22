from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Literal, Optional

from app.contracts import (
    AuthzDecision,
    DelegatedScope,
    MCPToolError,
    ReplayStore,
    enforce_obo_scope,
)

EnforcementMode = Literal["shadow", "enforce"]


@dataclass(frozen=True)
class AuditRecord:
    mode: EnforcementMode
    tool_name: str
    sub: str
    agent_node: str
    order_id: Optional[str]
    amount_cents: Optional[int]
    jti: str
    decision: AuthzDecision
    would_block: bool


class GuardrailMiddleware:
    def __init__(
        self,
        *,
        mode: EnforcementMode = "enforce",
        replay_store: Optional[ReplayStore] = None,
        audit_sink: Optional[Callable[[AuditRecord], None]] = None,
    ) -> None:
        self.mode = mode
        self.replay_store = replay_store
        self.audit_sink = audit_sink

    def execute_tool(
        self,
        *,
        scope: DelegatedScope,
        tool_name: str,
        order_id: Optional[str],
        amount_cents: Optional[int],
        handler: Callable[[], Dict[str, Any]],
        hitl_approved: bool = False,
        now_epoch: Optional[int] = None,
    ) -> Dict[str, Any]:
        decision = enforce_obo_scope(
            scope,
            tool_name=tool_name,
            order_id=order_id,
            amount_cents=amount_cents,
            replay_store=self.replay_store,
            now_epoch=now_epoch,
            hitl_approved=hitl_approved,
        )
        would_block = not decision.allowed
        record = AuditRecord(
            mode=self.mode,
            tool_name=tool_name,
            sub=scope.sub,
            agent_node=scope.agent_node,
            order_id=order_id,
            amount_cents=amount_cents,
            jti=scope.jti,
            decision=decision,
            would_block=would_block,
        )
        if self.audit_sink is not None:
            self.audit_sink(record)

        if would_block and self.mode == "enforce":
            code = decision.code
            assert code is not None
            raise MCPToolError(
                code,
                decision.reason,
                tool_name=tool_name,
                retryable=False,
            )

        payload = handler()
        if would_block and self.mode == "shadow":
            payload = {**payload, "shadow_warning": decision.reason, "shadow_code": decision.code}
        return payload
