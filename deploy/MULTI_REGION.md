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

## Customer region choice / cost limits
Customer sets `REGION` to the region they want and `ALLOWED_REGIONS` to the regions they permit (cost/compliance). Example single-region low cost: `REGION=us-west-2`, `ALLOWED_REGIONS=us-west-2`. Multi-region: `ALLOWED_REGIONS=us-west-2,us-east-1,eu-west-1`, each deployment sets its own `REGION`. `/health` reports region + allowed list and flags `region_not_allowed` if misconfigured.

## Customer steps
1. Pick regions + primary region (cost/compliance): set `REGION` per deployment, `ALLOWED_REGIONS` allowlist.
2. Plug IAM: OIDC issuer/audience, `tenant_id` claim.
3. Env/secrets per region: DATABASE_URL, REDIS_URL, REQUIRE_HITL_AUTH=true.
4. Provision regional Redis, Postgres replica, DNS/load balancer.
5. Integrate HITL fetch/decide in customer UI + webhook for `hitl.decided`.
6. UAT eval (synthetic data), shadow pilot, then enforce. No eval test data in production.
