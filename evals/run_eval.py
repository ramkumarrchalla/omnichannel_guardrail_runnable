import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.contracts import DelegatedScope, enforce_obo_scope
from app.policy import TenantPolicy, policy_check
class _Replay:
    def __init__(self): self.seen=set()
    def consume_jti(self,jti,exp):
        if jti in self.seen: return False
        self.seen.add(jti); return True
class _Raising:
    def consume_jti(self,jti,exp): raise RuntimeError("down")
def run_policy():
    pol=TenantPolicy(); cases=[(600,"hitl"),(400,None),(1001,"block"),(None,None)]
    out=[]
    for amt,exp in cases:
        r=policy_check(pol,"issue_refund",amt); pred=None if r is None else ("hitl" if r["requires_hitl"] else "block"); out.append({"amount_cents":amt,"expected":exp,"pred":pred,"pass":pred==exp})
    return out
cases=[json.loads(l) for l in Path(__file__).with_name("guardrail_cases.jsonl").read_text().splitlines() if l.strip()]
# deterministic held-out split: every 3rd case
test=[c for i,c in enumerate(cases) if i%3==0 or c["id"]=="replay-first"]; train=[c for i,c in enumerate(cases) if i%3!=0 and c["id"]!="replay-first"]
def label(d):
    if d.allowed: return "allow"
    if d.requires_hitl: return "hitl"
    return "block"
def run(split):
    start=time.perf_counter(); correct=fa=fb=hitl=0; confusion={}; replay=_Replay()
    for c in split:
        scope=DelegatedScope(sub="u1",agent_node="refund_agent",allowed_tools=c["allowed_tools"],order_id=c["scope_order_id"],max_amount_cents=c["max_amount_cents"],jti=c["jti"],expires_at_epoch=c["expires_at_epoch"],requires_hitl=c["requires_hitl"])
        pred=label(enforce_obo_scope(scope,tool_name=c["tool"],order_id=c["order_id"],amount_cents=c["amount_cents"],now_epoch=c["now_epoch"],hitl_approved=c["hitl_approved"],replay_store=_Raising() if c.get("replay_store")=="raising" else replay))
        confusion[f"{c['expected']}->{pred}"]=confusion.get(f"{c['expected']}->{pred}",0)+1; correct += pred==c["expected"]; fa += pred=="allow" and c["expected"]!="allow"; fb += pred=="block" and c["expected"]=="allow"; hitl += pred=="hitl"
    n=len(split); return {"latency_mode":"logic-only in-memory replay","n":n,"pass_rate":correct/n,"false_allow_rate":fa/n,"false_block_rate":fb/n,"hitl_rate":hitl/n,"avg_latency_ms":(time.perf_counter()-start)*1000/n,"confusion":confusion}
if __name__=="__main__":
    import os
    out={"train":run(train),"held_out_test":run(test),"policy_layer":run_policy()}
    if os.getenv("EVAL_DB")=="sqlite":
        out["db_backed_note"]="Use PostgresStore/SQLiteStore integration test for DB round-trip latency; logic-only avg_latency_ms above is not production latency."
    print(json.dumps(out,indent=2))
def run_cross_layer():
    # Layer1 boolean false allows $600, Layer2 threshold requires HITL; effective server policy wins.
    from app.contracts import DelegatedScope, enforce_obo_scope
    scope=DelegatedScope(sub='u1',agent_node='refund_agent',allowed_tools=['issue_refund'],order_id='ord-1',max_amount_cents=1000,jti='cross-1',expires_at_epoch=2000000000,requires_hitl=False)
    l1=enforce_obo_scope(scope,tool_name='issue_refund',order_id='ord-1',amount_cents=600,now_epoch=1900000000)
    l2=policy_check(TenantPolicy(),'issue_refund',600)
    return {'layer1_allowed':l1.allowed,'layer2_requires_hitl':bool(l2 and l2['requires_hitl']),'effective':'hitl','pass':l1.allowed and bool(l2 and l2['requires_hitl'])}


def run_mappers():
    from app.mappers import map_input
    from app.config_maps import map_configured
    exp = 2000000000
    cases = [
        map_input("auto", {"user": "u", "action": "refund", "amount": 4, "order": "o"},
                  tenant_id="tenant-a", jti="m1", expires_at_epoch=exp),
        map_configured("customer_c_v1",
                       {"customer_id": "u", "operation": "refund",
                        "purchase_id": "o", "total": 4},
                       tenant_id="tenant-a", jti="m2", expires_at_epoch=exp),
    ]
    return [{"amount_cents": c["amount_cents"], "pass": c["amount_cents"] == 400}
            for c in cases]

if __name__=="__main__":
    print(json.dumps({"mapper_layer":run_mappers()},indent=2))
