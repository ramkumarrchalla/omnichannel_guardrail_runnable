# Requirements

## Architecture
- Hexagonal ports & adapters; switchable database adapters: memory (tests), SQLite (local dev), Postgres (production, db/schema.sql). Select via DB_ADAPTER env; same store port: consume_jti, record_audit, enqueue_outbox.
- FastAPI gateway /health, /v1/guardrail/evaluate; shadow/enforce, OBO, replay jti, HITL, tenant isolation.
- Auth: dev JWT now; production OIDC JWKS RS256 iss/aud/exp.
- Policy DSL YAML per tenant: tool allowlist, amount cap, HITL threshold.
- Admin UI: policies, audit log, HITL queue.
- Rails: Stripe sandbox adapter + MCP client demo; no real money/PCI in MVP.
- Observability: traces, metrics, latency/cost; load/security tests.
- Eval: 60 cases held-out, false-allow gate in CI; expand dataset.
- Product: pricing, landing, pilot design partner.
