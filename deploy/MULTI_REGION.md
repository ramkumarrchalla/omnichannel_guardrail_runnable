# Multi-region design
One codebase, regional config only. No per-region branches.

## Topology
- App: stateless containers per region behind regional load balancer / global DNS.
- Postgres: single primary region for writes (replay/jti strong consistency), read replicas in other regions for audit/queue reads. Writes route to primary; do not multi-write replay_jti.
- Redis: regional per region (ElastiCache / Memorystore / Azure Cache) for rate limiting; accept looser global enforcement, avoid cross-region latency on security check. Fail-closed if regional Redis down.
- IAM: customer OIDC per tenant; JWKS cached regionally.
- Audit/outbox: append-only, eventual consistency OK; S3 export per region to regional bucket.
- Eval: CI + UAT only, synthetic data; production shadow metrics, no test data stored in prod.

## Env per region
REGION, DATABASE_URL (primary for writes), REDIS_URL (regional), OIDC_ISSUER, OIDC_AUDIENCE, REQUIRE_HITL_AUTH=true, DB_ADAPTER=postgres.

## Local simulation
docker compose up -d postgres keycloak redis
REDIS_URL=redis://localhost:6379/0 REGION=local uvicorn app.server:app --reload
Health shows region: GET /health
