# End-to-End Flow
1. Customer tenant onboards: Keycloak/Auth0 OIDC issuer, tenant policy in config/policies.yaml (allowed tools, max amount, HITL threshold).
2. User/agent obtains OIDC token with sub + tenant claims; agent creates DelegatedScope (tool, order_id, max_amount_cents, jti, expiry, requires_hitl).
3. MCP client calls POST /v1/guardrail/evaluate with Bearer token and correlation_id.
4. Gateway verifies OIDC JWKS (app/oidc.py) or dev JWT locally; tenant/subject mismatch blocks.
5. TenantPolicy checks tool allowlist, amount cap, HITL threshold (app/policy.py).
6. OBO contracts check tool/order/amount/expiry/HITL/replay (app/contracts.py); null/empty inputs fail closed.
7. Store consumes jti once (Postgres/SQLite/memory), writes audit_log and outbox event.
8. Decision: allow -> StripeSandboxRail refund; block -> reason/code; HITL -> hitl_queue pending + Admin UI approve/reject.
9. HITL decide writes outbox hitl.decided; approved action can retry with hitl_approved and new jti.
10. Eval CI: 82 cases, held-out n=29, mutations 14/14; integration tests Postgres + Keycloak when env set.
11. Pilot: shadow mode first, measure false-allow/block, HITL rate, latency, then enforce + paid pilot.
