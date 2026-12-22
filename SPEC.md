# Specification (SPEC.md)

## Scope & Product Tiers
- **CORE:** Contracts, `IAMAdapter` port, hybrid retrieval (`pgvector` + FTS) interfaces.
- **GUARDRAIL-MCP (Primary Wedge):** Fail-closed OBO scope verification, shadow/enforce modes, HITL approval binding, replay protection, audit logs.
- **LEDGER:** Append-only double-entry ledger, transactional outbox, webhook deduplication, dispute reserves.
- **FULFILLMENT:** Store inventory reservations with TTL, hyperlocal dispatch quotes, BOPIS fallback, refund-linked cancellations.
- **OMNICHANNEL:** Full storefront/booking/multi-channel ingress.

## Key Requirements
- **REQ-SEC-01:** Pluggable `IAMAdapter` (`mock_dev`, `oidc_jwks`, `entra_id`, `cognito`) with fail-closed factory lookup.
- **REQ-SEC-02:** Delegated OBO scopes bound to `sub`, `agent_node`, `allowed_tools`, `order_id`, `max_amount_cents`, `jti`, and `expires_at_epoch`.
- **REQ-SEC-03:** Shadow-mode (`enforcement_mode="shadow"`) records hypothetical denials without mutating/blocking live queues; `enforce` rejects on policy/scope failure.
- **REQ-FIN-01:** Monetary values stored in minor units (`cents`); refunds cannot exceed `captured_cents`.
- **REQ-FIN-02:** Upstream rails (e.g., Stripe MCP, private bank/ACH rails) sit behind `PaymentRailPort` with deterministic idempotency keys.
- **REQ-RET-01:** Hybrid retrieval combines `pgvector` cosine search (`vector(384)`) with Postgres `tsvector` FTS and SQL availability/price predicates.
