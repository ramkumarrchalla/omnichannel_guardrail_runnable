# Build Journey and Thoughts
Goal: real sellable guardrail product for AI agents moving money; pilot customers first, cloud marketplace later.
Steps: CI -> README/threat model -> eval 82 held-out -> FastAPI evaluate -> dev JWT tenant -> persistence replay/audit/outbox -> SQLite/Postgres adapters -> tenant policy/cache -> rate limit/correlation -> cross-layer HITL -> HITL queue/admin UI -> Stripe sandbox rail -> OIDC JWKS Keycloak -> Postgres adapter -> Docker Compose Postgres+Keycloak -> integration tests .env -> architecture/end-to-end docs -> metrics endpoint -> MVP branch mvp-v0.1.
Thoughts: verify tests/evals before push; fail closed nulls; mutation testing gives eval teeth; product metrics matter (false allow/block, latency, HITL rate, adoption, revenue); income/runway funds pilot; advertise free shadow pilots before paid ads; quantum project after guardrail.
Metrics: held-out n=29 100%, 0 false allow/block, mutations 14/14, pytest 19 passed 2 skipped in Muse checkout.

CI lesson Dec 24: committed .env broke CI (localhost integration/OIDC); .env stays local, only .env.example committed. Local-green is not CI-green when config differs.
