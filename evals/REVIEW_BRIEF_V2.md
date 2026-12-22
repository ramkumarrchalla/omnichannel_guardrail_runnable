# Independent Review Brief v2 — Guardrail Eval Harness

Supersedes `REVIEW_BRIEF.md`. Reflects the harness after the split fix,
confusion-matrix addition, and three boundary cases.

Self-contained brief for an external reviewer (human or AI). States facts and
open questions without conclusions, so the reviewer forms an independent verdict.

**Scope of review:** `app/contracts.py`, `app/policy.py`, `evals/run_eval.py`,
`evals/guardrail_cases.jsonl`, `tests/test_eval.py`

**Changes since v1:** split is now index-based (was value-equality based);
per-split confusion matrix added; dataset grew 60 -> 63 cases with
`boundary-999`, `boundary-1000`, `expiry-equal`.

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
4. `amount_cents > scope.max_amount_cents` -> `AMOUNT_EXCEEDS_CAP`
   (guarded by `amount_cents is not None and scope.max_amount_cents is not None`)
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

Note the layers derive HITL differently: Layer 1 from the boolean
`scope.requires_hitl`, Layer 2 from an amount threshold.

---

## Harness — `evals/run_eval.py`

```python
cases = 63 lines of JSONL
test  = cases[::3]
train = [c for i, c in enumerate(cases) if i % 3 != 0]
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
| `confusion` | dict keyed `"{expected}->{pred}"` |

---

## Dataset — `evals/guardrail_cases.jsonl` (63 cases)

Fields: `id, tool, allowed_tools, order_id, scope_order_id, amount_cents,
max_amount_cents, jti, expires_at_epoch, now_epoch, requires_hitl,
hitl_approved, expected`

- Label distribution: 21 allow / 33 block / 9 hitl
- `max_amount_cents` is 1000 in every case
- `amount_cents` values: 100, 150, 200, 250, 300, 350, 400, 450, 500 (x36),
  550, 600, 650, 700, 750, 800, 999, 1000, then 1001..1901 in 100-cent steps
- Boundary cases and their split placement (by index, `i % 3 == 0` -> test):

| index | id | split | discriminates |
|---|---|---|---|
| 60 | `boundary-999` | **held-out test** | nothing (control) |
| 61 | `boundary-1000` | train | cap `>` vs `>=` |
| 62 | `expiry-equal` | train | expiry `<=` vs `<` |

- `boundary-999` and `boundary-1000` both carry `requires_hitl: true,
  hitl_approved: false`, expected `hitl` — so they pass through check 4 and
  return at check 5.
- Zero cases with `scope_order_id: null`
- Zero cases with `max_amount_cents: null`
- Zero cases with `amount_cents: null`
- Zero cases with empty `jti`
- Zero cases exercise `replay_store` (harness never supplies one)
- Layer 2 `policy_check` is never invoked by the eval

---

## CI — `tests/test_eval.py`

- asserts `len(cases) >= 60`, `len(test) >= 20`
- asserts `run(test)["false_allow_rate"] == 0` and `pass_rate >= 0.95`

---

## Reported result

| Split | n | pass_rate | false_allow | false_block | hitl_rate | avg_latency_ms |
|---|---|---|---|---|---|---|
| train | 42 | 1.0 | 0.0 | 0.0 | 0.1429 | 0.0176 |
| held_out_test | 21 | 1.0 | 0.0 | 0.0 | 0.1429 | 0.0150 |

Confusion, both splits: diagonal only
(train 14/22/6, test 7/11/3 for allow/block/hitl).

---

## Mutation-test observation

Nine single-line mutations were seeded into `enforce_obo_scope`, with the eval
re-run after each. All nine lowered `pass_rate` on at least one split. Two were
detected on **train only**, with the held-out split still reporting 1.000:

| mutation | train | held-out test |
|---|---|---|
| cap `>` -> `>=` | 0.976 | 1.000 |
| cap `>` -> `<` | 0.405 | 0.333 |
| expiry `<=` -> `<` | 0.976 | 1.000 |
| expiry check removed | 0.881 | 0.905 |
| tool allowlist removed | 0.857 | 0.905 |
| order binding removed | 0.881 | 0.857 |
| cap check removed | 0.857 | 0.810 |
| HITL gate removed | 0.857 | 0.857 |
| HITL ignores approval | 0.905 | 0.905 |

Reviewers should treat these numbers as a claim to verify, not a given.

---

## Questions

1. Reproduce the mutation table. Do all nine mutations reduce `pass_rate`, and
   are the two off-by-one mutations in fact invisible to the held-out split?
   What is the mechanism that placed the discriminating cases in train?

2. Given the branch-return order and the dataset values, which of the six checks
   in `enforce_obo_scope` are exercised by at least one case, and which are never
   reached? Show reasoning per branch.

3. Check 4 is guarded by `amount_cents is not None and scope.max_amount_cents is
   not None`. What is the effective behaviour when `max_amount_cents` is `None`?
   Is any case covering it? What is the worst-case financial outcome?

4. Check 3 fires only when `scope.order_id is not None`. What happens with
   `scope_order_id: null`, and how does that interact with
   `AgentPolicy.require_order_binding` defaulting to `True`?

5. `false_block_rate` counts only `pred=="block" and expected=="allow"`. With the
   confusion matrix now present, is any misclassification still unobservable?

6. For `amount_cents=600` with `requires_hitl=false`, what does each of the two
   layers return? Is that a genuine conflict, and what determines the effective
   outcome in the middleware?

7. At n=21 with an observed `pass_rate` of 1.0, what is the 95% confidence
   interval on the true rate? What does that imply about asserting `>= 0.95`
   against that same split in CI?

8. Is `avg_latency_ms` a meaningful measure of policy-evaluation cost as
   implemented? What is it actually timing?

9. Rank the remaining coverage gaps by the financial risk each leaves open for a
   refund-issuing agent, and state what you would add first.

---

**Note to reviewer:** Verify each claim against the code and data rather than
assuming this description is complete. Flag anything stated above that you
believe is wrong.
