from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from app.auth import verify_bearer
import os
from app.oidc import verify_oidc
from app.store import make_store
from app.policy import get_policy, policy_check
from app.ratelimit import allow as rate_allow
import uuid, time
METRICS={"evaluations":0,"allowed":0,"blocked":0,"hitl":0,"latency_ms_total":0.0}
store = make_store()
from pydantic import BaseModel
from app.contracts import DelegatedScope, enforce_obo_scope
from app.mappers import map_input, transform_response
from app.config_maps import map_configured, response_configured
from app.decision import validate_decision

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
    mode: str = "enforce"

@app.get("/health")
def health():
    region = os.getenv("REGION", "local")
    allowed = [r.strip() for r in os.getenv("ALLOWED_REGIONS", region).split(",") if r.strip()]
    return {"status": "ok" if region in allowed else "region_not_allowed", "region": region, "allowed_regions": allowed}

@app.post("/v1/guardrail/evaluate")
def evaluate(req: GuardrailRequest, authorization: str | None = Header(default=None), x_correlation_id: str | None = Header(default=None)):
    _t0=time.time(); correlation_id = x_correlation_id or str(uuid.uuid4())
    if not rate_allow(req.tenant_id): raise HTTPException(429, "rate limited")
    if authorization:
        try: claims=verify_oidc(authorization.removeprefix("Bearer ")) if os.getenv("OIDC_ISSUER") else verify_bearer(authorization.removeprefix("Bearer "))
        except Exception as e: raise HTTPException(401,str(e))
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
    if result.get("requires_hitl"):
        hitl_id=str(uuid.uuid4()); result={**result,"hitl_id":hitl_id,"hitl_status":"pending"}
        store.enqueue_hitl({"hitl_id":hitl_id,"tenant_id":req.tenant_id,"sub":req.sub,"tool_name":req.tool_name,"order_id":req.order_id,"amount_cents":req.amount_cents,"jti":req.jti,"correlation_id":correlation_id})
    if req.mode == "shadow":
        shadow = "hitl" if result.get("requires_hitl") else ("allow" if result.get("allowed") else "block")
        result = {**result, "allowed": True, "requires_hitl": False, "mode": "shadow", "shadow_decision": shadow}
        result.pop("hitl_id", None); result.pop("hitl_status", None)
    elif req.mode != "enforce":
        raise HTTPException(422, "mode must be enforce or shadow")
    result = validate_decision({**result, "correlation_id": correlation_id})
    store.record_audit({"tenant_id": req.tenant_id, "sub": req.sub, "tool_name": req.tool_name, "jti": req.jti, "result": result})
    store.enqueue_outbox({"tenant_id": req.tenant_id, "event_type": "guardrail.evaluated", "payload": result})
    METRICS["evaluations"]+=1; METRICS["allowed"]+=bool(result.get("allowed")); METRICS["blocked"]+=not result.get("allowed") and not result.get("requires_hitl"); METRICS["hitl"]+=bool(result.get("requires_hitl")); METRICS["latency_ms_total"]+=(time.time()-_t0)*1000
    return result


class HitlDecision(BaseModel):
    approved: bool
    reviewer: str

def _hitl_claims(authorization):
    """Customer IAM plug-in: OIDC (Keycloak/Okta/Auth0) when OIDC_ISSUER set,
    dev JWT locally. Auth required when REQUIRE_HITL_AUTH=true or a token is sent."""
    if not authorization:
        if os.getenv("REQUIRE_HITL_AUTH") == "true":
            raise HTTPException(401, "authorization required")
        return None
    try:
        return verify_oidc(authorization.removeprefix("Bearer ")) if os.getenv("OIDC_ISSUER") else verify_bearer(authorization.removeprefix("Bearer "))
    except Exception as e:
        raise HTTPException(401, str(e))

@app.get("/v1/hitl/queue")
def hitl_queue(tenant_id: str | None = None, authorization: str | None = Header(default=None)):
    claims = _hitl_claims(authorization)
    if claims:
        if tenant_id and tenant_id != claims["tenant_id"]:
            raise HTTPException(403, "tenant mismatch")
        tenant_id = claims["tenant_id"]
    return {"items": store.list_hitl(tenant_id)}

@app.post("/v1/hitl/{hitl_id}/decide")
def hitl_decide(hitl_id: str, body: HitlDecision, authorization: str | None = Header(default=None)):
    claims = _hitl_claims(authorization)
    if claims:
        existing = [i for i in store.list_hitl(claims["tenant_id"]) if i.get("hitl_id") == hitl_id]
        if not existing:
            raise HTTPException(404, "pending HITL item not found for tenant")
    item=store.decide_hitl(hitl_id, body.approved, body.reviewer)
    if not item: raise HTTPException(404,"pending HITL item not found")
    store.enqueue_outbox({"tenant_id":item.get("tenant_id"),"event_type":"hitl.decided","payload":item})
    return item


@app.get("/admin/hitl", response_class=HTMLResponse)
def hitl_admin():
    return """<!doctype html><title>HITL Queue</title><h1>HITL Queue</h1><div id=q>Loading…</div>
<script>
async function load(){let r=await fetch('/v1/hitl/queue');let d=await r.json();
q.innerHTML=d.items.map(i=>`<p>${i.hitl_id} ${i.tool_name} $${(i.amount_cents||0)/100} ${i.status}
<button onclick="decide('${i.hitl_id}',true)">Approve</button>
<button onclick="decide('${i.hitl_id}',false)">Reject</button></p>`).join('')||'No items'}
async function decide(id,approved){await fetch(`/v1/hitl/${id}/decide`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({approved,reviewer:'admin'})});load()}
load()</script>"""


@app.get("/metrics")
def metrics():
    n=METRICS["evaluations"] or 1
    return {**METRICS,"avg_latency_ms":METRICS["latency_ms_total"]/n,"hitl_rate":METRICS["hitl"]/n,"block_rate":METRICS["blocked"]/n}


class MappedRequest(BaseModel):
    mapper: str = "auto"
    tenant_id: str = "tenant-a"
    mode: str = "enforce"
    jti: str
    expires_at_epoch: int
    payload: dict
    response_format: str = "simple"

@app.post("/v1/guardrail/evaluate-mapped")
def evaluate_mapped(req: MappedRequest, authorization: str | None = Header(default=None), x_correlation_id: str | None = Header(default=None)):
    """Customer-schema input -> mapper -> canonical evaluate. Fail closed 422."""
    try:
        try:
            canonical = map_input(req.mapper, req.payload, tenant_id=req.tenant_id,
                                  jti=req.jti, expires_at_epoch=req.expires_at_epoch)
        except ValueError:
            canonical = map_configured(req.mapper, req.payload, tenant_id=req.tenant_id,
                                       jti=req.jti, expires_at_epoch=req.expires_at_epoch)
    except ValueError as e:
        raise HTTPException(422, str(e))
    result = evaluate(GuardrailRequest(**canonical), authorization=authorization,
                      x_correlation_id=x_correlation_id)
    try:
        try:
            return transform_response(req.response_format, result)
        except ValueError:
            return response_configured(req.response_format, result)
    except ValueError as e:
        raise HTTPException(422, str(e))
