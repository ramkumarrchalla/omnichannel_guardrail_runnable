from dataclasses import dataclass
@dataclass(frozen=True)
class TenantPolicy:
    tenant_id: str = "tenant-a"
    allowed_tools: tuple = ("issue_refund",)
    max_amount_cents: int = 1000
    hitl_threshold_cents: int = 500
POLICIES = {"tenant-a": TenantPolicy()}
def get_policy(tenant_id): return POLICIES.get(tenant_id, TenantPolicy(tenant_id=tenant_id))
def policy_check(policy, tool_name, amount_cents):
    if tool_name not in policy.allowed_tools: return {"allowed": False, "reason": "Tool not in tenant policy", "code": "TOOL_NOT_ALLOWED", "requires_hitl": False}
    if amount_cents is not None and amount_cents > policy.max_amount_cents: return {"allowed": False, "reason": "Amount exceeds tenant policy cap", "code": "AMOUNT_EXCEEDS_CAP", "requires_hitl": False}
    if amount_cents is not None and amount_cents > policy.hitl_threshold_cents: return {"allowed": False, "reason": "HITL required above threshold", "code": "HITL_REQUIRED", "requires_hitl": True}
    return None
