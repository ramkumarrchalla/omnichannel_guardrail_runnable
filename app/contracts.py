from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Callable, Dict, List, Optional, Protocol


class Role(str, Enum):
    CUSTOMER = "customer"
    VENDOR = "vendor"
    SUPPORT_AGENT = "support_agent"
    FINANCE_APPROVER = "finance_approver"
    ADMIN = "admin"


class AuthzErrorCode(str, Enum):
    INVALID_TOKEN = "INVALID_TOKEN"
    EXPIRED_SCOPE = "EXPIRED_SCOPE"
    REPLAYED_JTI = "REPLAYED_JTI"
    TOOL_NOT_ALLOWED = "TOOL_NOT_ALLOWED"
    ORDER_MISMATCH = "ORDER_MISMATCH"
    AMOUNT_EXCEEDS_CAP = "AMOUNT_EXCEEDS_CAP"
    HITL_REQUIRED = "HITL_REQUIRED"
    OWNERSHIP_DENIED = "OWNERSHIP_DENIED"
    REPLAY_STORE_UNAVAILABLE = "REPLAY_STORE_UNAVAILABLE"


@dataclass(frozen=True)
class Principal:
    sub: str
    role: Role
    scopes: List[str] = field(default_factory=list)
    tenant_id: str = "default"
    vendor_id: Optional[str] = None
    store_ids: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class DelegatedScope:
    sub: str
    agent_node: str
    allowed_tools: List[str]
    order_id: Optional[str] = None
    max_amount_cents: Optional[int] = None
    jti: str = ""
    expires_at_epoch: int = 0
    requires_hitl: bool = False


@dataclass(frozen=True)
class AgentPolicy:
    agent_node: str
    allowed_tools: List[str]
    hitl_tools: List[str] = field(default_factory=list)
    max_amount_cents_by_tool: Dict[str, int] = field(default_factory=dict)
    require_order_binding: bool = True


@dataclass(frozen=True)
class AuthzDecision:
    allowed: bool
    reason: str
    code: Optional[AuthzErrorCode] = None
    requires_hitl: bool = False
    policy_version: str = "v1"


class MCPToolError(Exception):
    def __init__(
        self,
        code: AuthzErrorCode,
        message: str,
        *,
        tool_name: str,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.tool_name = tool_name
        self.retryable = retryable


class ReplayStore(Protocol):
    def consume_jti(self, jti: str, expires_at_epoch: int) -> bool:
        """Return True if jti is unseen and recorded; False if already used."""
        ...


class IAMAdapter(Protocol):
    def verify_token(self, token: str) -> Principal: ...

    def mint_delegated_scope(
        self,
        principal: Principal,
        agent_node: str,
        tool_name: str,
        order_id: Optional[str] = None,
        max_amount_cents: Optional[int] = None,
        ttl_seconds: int = 120,
    ) -> DelegatedScope: ...


def enforce_obo_scope(
    scope: DelegatedScope,
    *,
    tool_name: str,
    order_id: Optional[str],
    amount_cents: Optional[int],
    replay_store: Optional[ReplayStore] = None,
    now_epoch: Optional[int] = None,
    hitl_approved: bool = False,
) -> AuthzDecision:
    now = now_epoch if now_epoch is not None else int(datetime.now(timezone.utc).timestamp())

    if scope.expires_at_epoch <= now:
        return AuthzDecision(False, "Delegated OBO scope has expired", AuthzErrorCode.EXPIRED_SCOPE)

    if tool_name not in scope.allowed_tools:
        return AuthzDecision(
            False,
            f"Tool '{tool_name}' is not in delegated allowlist",
            AuthzErrorCode.TOOL_NOT_ALLOWED,
        )

    if scope.order_id is not None and order_id != scope.order_id:
        return AuthzDecision(
            False,
            f"Order '{order_id}' does not match scoped order '{scope.order_id}'",
            AuthzErrorCode.ORDER_MISMATCH,
        )

    if amount_cents is not None and scope.max_amount_cents is not None:
        if amount_cents > scope.max_amount_cents:
            return AuthzDecision(
                False,
                f"Amount {amount_cents} exceeds max_amount_cents {scope.max_amount_cents}",
                AuthzErrorCode.AMOUNT_EXCEEDS_CAP,
            )

    if scope.requires_hitl and not hitl_approved:
        return AuthzDecision(
            False,
            f"HITL approval required before executing '{tool_name}'",
            AuthzErrorCode.HITL_REQUIRED,
            requires_hitl=True,
        )

    if replay_store is not None:
        try:
            consumed = replay_store.consume_jti(scope.jti, scope.expires_at_epoch)
        except Exception:
            return AuthzDecision(
                False,
                "Replay store unavailable; failing closed",
                AuthzErrorCode.REPLAY_STORE_UNAVAILABLE,
            )
        if not scope.jti or not consumed:
            return AuthzDecision(False, "OBO token jti already used or missing", AuthzErrorCode.REPLAYED_JTI)

    return AuthzDecision(True, "Allowed")


IAMFactory = Callable[[Dict[str, str]], IAMAdapter]
_IAM_REGISTRY: Dict[str, IAMFactory] = {}


def register_iam_adapter(provider: str, factory: IAMFactory) -> None:
    _IAM_REGISTRY[provider.lower()] = factory


def build_iam_adapter(provider: str, config: Optional[Dict[str, str]] = None) -> IAMAdapter:
    key = provider.lower()
    if key not in _IAM_REGISTRY:
        raise ValueError(f"Unsupported IAM_PROVIDER '{provider}'. Registered: {sorted(_IAM_REGISTRY)}")
    return _IAM_REGISTRY[key](config or {})
