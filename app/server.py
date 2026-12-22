from fastapi import FastAPI, Header, HTTPException
from app.auth import verify_bearer
from app.store import make_store
from app.policy import get_policy, policy_check
from app.ratelimit import allow as rate_allow
import uuid
store = make_store()
from pydantic import BaseModel
from app.contracts import DelegatedScope, enforce_obo_scope

app = FastAPI(title="Agentic Finance Guardrail Gateway", version="0.1.0")

class GuardrailRequest(BaseModel):
    sub: str
    agent_node: str = "refund_agent"
    tool_name: str = "issue_refund"
    allowed_tools: list[str] = ["issue_refund"]
    order_id: str | None = "ord-1"
    scope_order_id: str | None = "ord-1"
    amount_cents: int | None = 500
    max_amount_cents: int | None = 1000
    jti: str
    expires_at_epoch: int
    requires_hitl: bool = False
    hitl_approved: bool = False
    tenant_id: str = "tenant-a"

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/v1/guardrail/evaluate")
def evaluate(req: GuardrailRequest, authorization: str | None = Header(default=None), x_correlation_id: str | None = Header(default=None)):
    correlation_id = x_correlation_id or str(uuid.uuid4())
    if not rate_allow(req.tenant_id): raise HTTPException(429, "rate limited")
    if authorization:
        try: claims=verify_bearer(authorization.removeprefix("Bearer "))
        except ValueError as e: raise HTTPException(401,str(e))
        if claims["tenant_id"] != req.tenant_id: raise HTTPException(403,"tenant mismatch")
        if claims["sub"] != req.sub: raise HTTPException(403,"subject mismatch")
    scope = DelegatedScope(sub=req.sub, agent_node=req.agent_node, allowed_tools=req.allowed_tools, order_id=req.scope_order_id, max_amount_cents=req.max_amount_cents, jti=req.jti, expires_at_epoch=req.expires_at_epoch, requires_hitl=req.requires_hitl)
    pol = policy_check(get_policy(req.tenant_id), req.tool_name, req.amount_cents) if not req.hitl_approved else None
    decision = enforce_obo_scope(scope, tool_name=req.tool_name, order_id=req.order_id, amount_cents=req.amount_cents, hitl_approved=req.hitl_approved)
    if pol:
        result = {**pol, "policy_version": "tenant-policy-v1"}
    elif decision.allowed and not store.consume_jti(req.tenant_id, req.jti):
        result = {"allowed": False, "reason": "Replayed jti", "code": "REPLAYED_JTI", "requires_hitl": False, "policy_version": decision.policy_version}
    else:
        result = {"allowed": decision.allowed, "reason": decision.reason, "code": decision.code.value if decision.code else None, "requires_hitl": decision.requires_hitl, "policy_version": decision.policy_version}
    store.record_audit({"tenant_id": req.tenant_id, "sub": req.sub, "tool_name": req.tool_name, "jti": req.jti, "result": {**result, "correlation_id": correlation_id}})
    store.enqueue_outbox({"tenant_id": req.tenant_id, "event_type": "guardrail.evaluated", "payload": result})
    return {**result,"correlation_id":correlation_id}
