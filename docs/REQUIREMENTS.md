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
- From Qwen review (important): rate limiting per tenant/IP, audit correlation_id/request_id + SIEM export, OBO delegation chain validation, tenant_id enforced in every DB query, HITL queue table/status/webhook. Reject HS256/session examples; production OIDC JWKS.

## Eval in UAT, not production data
Run guardrail eval in CI and UAT/staging with synthetic/test data; do not store eval test data in production. Production uses shadow sampling/metrics only, no synthetic records in prod audit/outbox. DB-backed eval latency measured in UAT with Postgres/Redis. Promotion gate: eval pass, 0 false-allow on held-out, mutations caught, then deploy.

## Multi-region
Stateless app per region; single-primary Postgres writes for replay consistency, regional read replicas; regional Redis rate limiting fail-closed; customer OIDC JWKS; audit/outbox eventual; eval CI/UAT only. See deploy/MULTI_REGION.md.
Customer-configurable region: REGION + ALLOWED_REGIONS for cost/compliance limits, health reports misconfiguration.

- Customer input mappers/transformers at edge (versioned per customer), canonical internal contract, fail closed on unknown tool/missing fields; config-driven mapping later.

- Architecture principle: core guardrail stays same; flexibility at edges via adapters - MCP payment tool adapters (Stripe/PayPal/Square), IAM adapters (OIDC/customer IAM), request mappers, response transformers.

- Simple default integration, advanced config optional; do not complicate customer onboarding.

- Implemented config maps, strict Decision, MCP allowlist, mapper eval, shadow mode, SQS outbox publisher.
