# Product Spec: Agentic Finance Guardrail Gateway

## Problem
AI agents calling MCP tools can move money. Enterprises need policy, delegation, replay protection, HITL, audit, and reconciliation outside the model.

## Buyer
Fintech, commerce, support platforms deploying refund/payout agents.

## MVP
- FastAPI gateway: /health, /v1/guardrail/evaluate
- OBO delegation, policy allowlist, amount cap, order binding, expiry
- Shadow/enforce modes, HITL, replay jti
- Eval dataset + CI gate, false-allow metric

## Next steps in order
1. OIDC/OAuth2 IAM adapter + tenant isolation
2. Postgres persistence: replay, audit, outbox, policies
3. Policy DSL + admin UI
4. Sandbox rail adapter: Stripe test mode refund behind guardrail; MCP client demo
5. Observability: OpenTelemetry traces, metrics, latency/cost dashboard
6. Load/security tests, threat model review
7. Pricing page, pilot design partner, landing page

## Non-goals MVP
Real money movement, custody, PCI card handling, autonomous payouts without HITL.

## Success metrics
False-allow 0% held-out, p95 evaluate latency <50ms local, audit completeness 100%, duplicate refund blocked in replay test.
