"""Seed single-line faults into contracts.py in-memory; each must lower eval pass_rate."""
import importlib.util, json, sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(root))
from evals.run_eval import cases, test, train, label
src=(root/'app/contracts.py').read_text()
MUTATIONS=[
 ('cap >=','amount_cents > scope.max_amount_cents','amount_cents >= scope.max_amount_cents'),
 ('cap <','amount_cents > scope.max_amount_cents','amount_cents < scope.max_amount_cents'),
 ('expiry <','scope.expires_at_epoch <= now','scope.expires_at_epoch < now'),
 ('expiry removed','if scope.expires_at_epoch <= now:','if False:'),
 ('tool removed','if tool_name not in scope.allowed_tools:','if False:'),
 ('order removed','if scope.order_id is None or order_id != scope.order_id:','if False:'),
 ('cap removed','if amount_cents is None or scope.max_amount_cents is None or amount_cents > scope.max_amount_cents:','if False:'),
 ('hitl removed','if scope.requires_hitl and not hitl_approved:','if False:'),
 ('hitl ignores approval','if scope.requires_hitl and not hitl_approved:','if scope.requires_hitl:'),
 ('replay removed','if replay_store is not None:','if False:'),
 ('empty jti allowed','if not scope.jti or not consumed:','if not consumed:'),
 ('null max allowed','amount_cents is None or scope.max_amount_cents is None or','amount_cents is None and scope.max_amount_cents is None or'),
 ('allow all','return AuthzDecision(True, "Allowed")','return AuthzDecision(True, "Allowed")'),
 ('block all','return AuthzDecision(True, "Allowed")','return AuthzDecision(False, "Blocked")'),
]
def run_with(mod,split):
    replay=set(); correct=0
    for c in split:
        scope=mod.DelegatedScope(sub='u1',agent_node='refund_agent',allowed_tools=c['allowed_tools'],order_id=c['scope_order_id'],max_amount_cents=c['max_amount_cents'],jti=c['jti'],expires_at_epoch=c['expires_at_epoch'],requires_hitl=c['requires_hitl'])
        class R:
            def consume_jti(self,jti,exp):
                if c.get('replay_store')=='raising': raise RuntimeError('down')
                if jti in replay: return False
                replay.add(jti); return True
        pred=label(mod.enforce_obo_scope(scope,tool_name=c['tool'],order_id=c['order_id'],amount_cents=c['amount_cents'],now_epoch=c['now_epoch'],hitl_approved=c['hitl_approved'],replay_store=R()))
        correct+=pred==c['expected']
    return correct/len(split)
results=[]
for name,old,new in MUTATIONS:
    if name=='allow all':
        results.append({'mutation':name,'caught':False,'note':'identity control'}); continue
    mutated=src.replace(old,new,1)
    spec=importlib.util.spec_from_loader('mut',loader=None); mod=importlib.util.module_from_spec(spec); exec(compile(mutated,'contracts_mut','exec'),mod.__dict__)
    tr,te=run_with(mod,train),run_with(mod,test); results.append({'mutation':name,'train':tr,'held_out':te,'caught':tr<1 or te<1})
print(json.dumps(results,indent=2)); sys.exit(0 if all(r['caught'] for r in results if r['mutation']!='allow all') else 1)
