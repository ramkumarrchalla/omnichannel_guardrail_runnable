# Build Journey and Thoughts
Goal: real sellable guardrail product for AI agents moving money; pilot customers first, cloud marketplace later.
Steps: CI -> README/threat model -> eval 82 held-out -> FastAPI evaluate -> dev JWT tenant -> persistence replay/audit/outbox -> SQLite/Postgres adapters -> tenant policy/cache -> rate limit/correlation -> cross-layer HITL -> HITL queue/admin UI -> Stripe sandbox rail -> OIDC JWKS Keycloak -> Postgres adapter -> Docker Compose Postgres+Keycloak -> integration tests .env -> architecture/end-to-end docs -> metrics endpoint -> MVP branch mvp-v0.1.
Thoughts: verify tests/evals before push; fail closed nulls; mutation testing gives eval teeth; product metrics matter (false allow/block, latency, HITL rate, adoption, revenue); income/runway funds pilot; advertise free shadow pilots before paid ads; quantum project after guardrail.
Metrics: held-out n=29 100%, 0 false allow/block, mutations 14/14, pytest 19 passed 2 skipped in Muse checkout.

Keycloak: docs/KEYCLOAK_SETUP.md realm guardrail client guardrail-api tenant_id claim. Test: docker compose up -d, set .env DATABASE_URL/OIDC_ISSUER, pytest -q, python evals/run_eval.py, python evals/run_mutations.py, pytest -q tests/test_integration.py.

Pending production: 1 local integration pass 2 Stripe test demo 3 cloud deployment secrets/HTTPS 4 observability/security 5 pilot/pricing/support 6 product name/domain/trademark 7 cloud credits. Work 6-7 together tomorrow morning.
Production checklist added docs/PRODUCTION_CHECKLIST.md. Name candidate OBOShield search-unused, trademark/domain pending. Credits draft needs company info.
Company for now: redifcard.com, change later if needed. Product candidate OBOShield.
Tomorrow morning: name/trademark/domain, cloud credits with redifcard.com, local integration, Stripe test, deployment, pilot outreach. In between complete repo-feasible production items and report details.
Company/product: OBOShield Cyber Labs / OBOShield, agentic+non-agent on-behalf-of guardrails. Redifcard parent/legal initially.
Local integration Dec24: 2 passed Postgres+Keycloak.
PayPal sandbox MCP rail adapter added.
Stripe+Square sandbox rails: Stripe existing, Square added.
LocalStack local AWS profile added.
Proprietary LICENSE added, public demo open-core, production private.
Improvements first: security/pricing docs, private prod/deployment/trademark pending external.
LocalStack latest needs auth, pinned 3.8.1 community.

CI fix Dec 24: app/stripe_rail.py was missing on GitHub main while tests/test_product_steps.py imported it, causing CI collection error; pushed the existing adapter to main. Local pytest 21 passed, 2 skipped before push; CI confirmation separate.
LocalStack 3.8.1 running on Ram laptop Dec 24 evening, S3 available. Added S3 audit export adapter app/s3_audit.py, unit test tests/test_s3_audit.py, LocalStack integration test gated by LOCALSTACK_ENDPOINT, boto3 requirement, docs/LOCAL_AWS.md run packet.
Scaling review implemented Dec 25: CI requirements keep psycopg[binary]+boto3+redis, conftest path fixed, Redis sliding-window rate limit (REDIS_URL, regional, fail-closed, memory default), schema aligned with PostgresStore + hitl_queue + replay cleanup script, eval latency labelled logic-only in-memory. Multi-region decision: single-primary Postgres + regional Redis, replay strong consistency.
HITL API-first Dec 25: customer UI fetch/decide, customer IAM via OIDC_ISSUER/AUDIENCE/JWKS, tenant-scoped queue/decide, REQUIRE_HITL_AUTH production, docs/HITL_API.md, tests/test_hitl_auth.py. Admin UI demo only.
HITL auth tests monkeypatch OIDC_ISSUER off (local .env Keycloak) so dev JWT tests pass locally and CI.
Requirement added Dec 25: eval in CI/UAT with synthetic data, no test data stored in production; production shadow metrics only.
Multi-region changes Dec 25: Redis compose service, REGION/REDIS_URL env example, /health region, deploy/MULTI_REGION.md topology, requirements captured. Actual cloud deployment pending accounts/credits.
Region choice Dec 25: REGION + ALLOWED_REGIONS customer config for cost limits, /health validation.
Docs Dec 25: HITL triggers/config and multi-region customer steps added to docs/HITL_API.md and deploy/MULTI_REGION.md.

- Redis rate limit made atomic via Lua EVAL check-and-add (external review race fix); verified pytest/eval/mutations before push.

- Input mapper layer: app/mappers.py customer_a_v1/customer_b_v1 -> canonical GuardrailRequest, POST /v1/guardrail/evaluate-mapped, unknown tool/missing amount fail closed 422; mapper tests added.

- Core-stable/edge-adapters principle recorded: MCP payment adapters, IAM adapters, request mappers, response transformers; core unchanged per customer.

- Response transformers: canonical decision -> customer_a_v1 {status,reason,ref} / customer_b_v1 {decision,code,trace_id} / canonical; evaluate-mapped response_format, unknown format 422.

- Simple default integration: evaluate-mapped defaults mapper=auto (common field names) and response_format=simple {status,reason,ref}; advanced mappers/formats optional. Opinionated defaults, adapters for exceptions.

- Next steps implemented: config-driven maps config/maps.json customer_c_v1 validated allowlists, strict Pydantic Decision extra=forbid, MCP response allowlist/redaction, mapper eval layer, shadow mode per request (logs shadow_decision, allows), SQS outbox publisher adapter injectable/LocalStack.
DB-backed latency UAT Dec 26: evals/run_db_latency.py measures evaluate path with Postgres store + Redis rate limiter, synthetic cases only, p50/p95/p99, clear SKIP if DATABASE_URL/REDIS_URL or services absent, refuses non-local DB host unless UAT_ALLOW_REMOTE_DB=1. tests/test_db_latency.py covers percentile/skip logic. db/schema.sql aligned with PostgresStore columns (audit sub/tool_name/decision, outbox event_type/payload, hitl updated_at) plus idempotent alters for old volumes. Ram local run pending: docker compose up -d postgres redis, set DATABASE_URL/REDIS_URL, python evals\run_db_latency.py.
