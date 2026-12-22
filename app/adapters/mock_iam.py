from __future__ import annotations

import time
import uuid
from typing import Dict, List, Optional

from app.contracts import DelegatedScope, Principal, Role


class MockDevIAMAdapter:
    """Local/CI IAM adapter implementing IAMAdapter protocol."""

    def __init__(self, config: Optional[Dict[str, str]] = None) -> None:
        self.tenant_id = (config or {}).get("tenant_id", "tenant-demo")

    def verify_token(self, token: str) -> Principal:
        if not token or token == "invalid":
            raise PermissionError("Invalid bearer token")
        parts = token.split(":")
        sub = parts[1] if len(parts) > 1 else "user-demo"
        role_val = parts[2] if len(parts) > 2 else Role.SUPPORT_AGENT.value
        role = Role(role_val)
        return Principal(sub=sub, role=role, scopes=["refunds:write"], tenant_id=self.tenant_id)

    def mint_delegated_scope(
        self,
        principal: Principal,
        agent_node: str,
        tool_name: str,
        order_id: Optional[str] = None,
        max_amount_cents: Optional[int] = None,
        ttl_seconds: int = 120,
        allowed_tools: Optional[List[str]] = None,
        requires_hitl: bool = True,
    ) -> DelegatedScope:
        now = int(time.time())
        tools = allowed_tools if allowed_tools is not None else [tool_name]
        return DelegatedScope(
            sub=principal.sub,
            agent_node=agent_node,
            allowed_tools=tools,
            order_id=order_id,
            max_amount_cents=max_amount_cents,
            jti=f"jti-{uuid.uuid4().hex[:12]}",
            expires_at_epoch=now + ttl_seconds,
            requires_hitl=requires_hitl,
        )
