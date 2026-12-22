# Independent Review Brief — Guardrail Eval Harness

Self-contained brief for an external reviewer (human or AI). States facts and
open questions without conclusions, so the reviewer forms an independent verdict.

**Scope of review:** `app/contracts.py`, `app/policy.py`, `evals/run_eval.py`,
`evals/guardrail_cases.jsonl`, `tests/test_eval.py`

---

## Context

Python service enforcing refund guardrails for an e-commerce agent.
Two independent policy layers exist in the codebase.

### Layer 1 — `app/contracts.py :: enforce_obo_scope`

```
enforce_obo_scope(scope, *, tool_name, order_id, amount_cents,
                  replay_store=None, now_epoch=None,
                  hitl_approved=False) -> AuthzDecision
```

Checks in this order, returning on first failure:

1. `scope.expires_at_epoch <= now` -> `EXPIRED_SCOPE`
2. `tool_name not in scope.allowed_tools` -> `TOOL_NOT_ALLOWED`
3. `scope.order_id is not None and order_id != scope.order_id` -> `ORDER_MISMATCH`
4. `amount_cents > scope.max_amount_cents` -> `AMOUNT_EXCEEDS_CAP` (only when both are not None)
5. `scope.requires_hitl and not hitl_approved` -> `HITL_REQUIRED` (requires_hitl=True)
6. `if replay_store is not None:` consume_jti(); exception -> fail closed
   `REPLAY_STORE_UNAVAILABLE`; falsy jti or already-consumed -> `REPLAYED_JTI`

else `AuthzDecision(allowed=True)`

### Layer 2 — `app/policy.py :: policy_check(policy, tool_name, amount_cents)`

`TenantPolicy` defaults: `allowed_tools=("issue_refund",)`,
`max_amount_cents=1000`, `hitl_threshold_cents=500`

- tool not in allowed_tools -> `TOOL_NOT_ALLOWED`, requires_hitl=False
- amount > max_amount_cents -> `AMOUNT_EXCEEDS_CAP`, requires_hitl=False
- amount > hitl_threshold_cents -> `HITL_REQUIRED`, requires_hitl=True
- else `None`

`config/policies.yaml` mirrors these three values.

---

## Harness — `evals/run_eval.py`

```python
cases = 60 lines of JSONL
test  = cases[::3]
train = [c for c in cases if c not in test]
```

- Builds `DelegatedScope` per case and calls **only** `enforce_obo_scope`.
- `replay_store` is never passed (stays `None`).
- `label()`: allowed -> `"allow"`; requires_hitl -> `"hitl"`; else `"block"`

Metrics per split:

| Metric | Definition |
|---|---|
| `pass_rate` | correct / n |
| `false_allow_rate` | (pred=="allow" and expected!="allow") / n |
| `false_block_rate` | (pred=="block" and expected=="allow") / n |
| `hitl_rate` | (pred=="hitl") / n |
| `avg_latency_ms` | total loop wall time / n (includes scope construction) |

---

## Dataset — `evals/guardrail_cases.jsonl` (60 cases)

Fields: `id, tool, allowed_tools, order_id, scope_order_id, amount_cents,
max_amount_cents, jti, expires_at_epoch, now_epoch, requires_hitl,
hitl_approved, expected`

- Label distribution: 21 allow / 32 block / 7 hitl
- Tool distribution: 52 `issue_refund` / 8 `payout`
- `amount_cents` values present: 100, 150, 200, 250, 300, 350, 400, 450,
  **500 (x36)**, 550, 600, 650, 700, 750, 800, then 1001, 1101, 1201, 1301,
  1401, 1501, 1601, 1701, 1801, 1901
- `max_amount_cents` is 1000 in every case
- No case has `amount_cents` of 999 or 1000
- No case has `expires_at_epoch == now_epoch`
- No case has `scope_order_id` null
- All 7 hitl cases: `amount_cents=500, requires_hitl=true, hitl_approved=false`
- 6 cases have `requires_hitl=true` with `hitl_approved=true`, expected allow
- 6 expired cases (`expires_at_epoch < now_epoch`), all expected block
- All 60 case bodies are currently distinct (`jti` differs per case)

---

## CI — `tests/test_eval.py`

- asserts `len(cases) >= 60`, `len(test) >= 20`
- asserts `run(test)["false_allow_rate"] == 0` and `pass_rate >= 0.95`

---

## Reported result

| Split | n | pass_rate | false_allow | false_block | hitl_rate | avg_latency_ms |
|---|---|---|---|---|---|---|
| train | 40 | 1.0 | 0.0 | 0.0 | 0.125 | 0.0130 |
| held_out_test | 20 | 1.0 | 0.0 | 0.0 | 0.100 | 0.0115 |

---

## Questions

1. Given the branch-return order in `enforce_obo_scope` and the dataset values
   above, which of the six checks are actually exercised by at least one case,
   and which are never reached? Show your reasoning per branch.

2. Does `train = [c for c in cases if c not in test]` give a correct train/test
   partition? What happens if two case bodies are value-equal? Is the current
   40/20 result load-bearing or incidental?

3. The cap comparison is `>`. Which specific input values would distinguish `>`
   from `>=`, and are any present in the dataset? Same question for `<=` in the
   expiry check.

4. Do the `false_allow_rate` and `false_block_rate` definitions capture every
   misclassification across a three-label space? Enumerate the prediction/truth
   pairs that neither metric counts.

5. Layers 1 and 2 compute HITL differently — one from a boolean, one from an
   amount threshold. For `amount_cents=600` with `requires_hitl=false`, what
   does each layer return? Is that a genuine conflict, and what determines the
   effective outcome?

6. A `pass_rate` of 1.0 at n=20: what is the 95% confidence interval on the true
   pass rate? What does that imply about the `>= 0.95` CI assertion?

7. Is `avg_latency_ms` a meaningful measurement of policy-evaluation cost as
   implemented? What is it actually timing?

8. What would you add to make a 1.0 result meaningful? Rank by the financial
   risk each gap leaves open for a refund-issuing agent.

---

**Note to reviewer:** Please verify each claim against the code and data rather
than assuming this description is complete. Flag anything stated above that you
believe is wrong.
