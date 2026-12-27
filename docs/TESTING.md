# Testing

## Unit + eval tests
PowerShell:
```powershell
cd C:\projects\e-commerce\omnichannel_guardrail_runnable
git pull
pip install -r requirements.txt
pytest -q
python evals\run_eval.py
```

cmd:
```bat
cd C:\projects\e-commerce\omnichannel_guardrail_runnable
git pull
pip install -r requirements.txt
pytest -q
python evals\run_eval.py
```

## OpenAPI manual test
```powershell
uvicorn app.server:app --reload
```
Open http://127.0.0.1:8000/docs
1. Expand POST /v1/guardrail/evaluate
2. Click Try it out (fields editable only after this)
3. Leave authorization blank for local test, or paste Bearer token
4. Edit JSON body, click Execute

Allow sample:
```json
{"sub":"u1","jti":"j1","expires_at_epoch":2000000000,"tenant_id":"tenant-a","amount_cents":500}
```
Expected: allowed true

Block sample: amount_cents 5000
Expected: allowed false, code AMOUNT_EXCEEDS_CAP

HITL sample: requires_hitl true, hitl_approved false
Expected: allowed false, requires_hitl true

## CI
GitHub Actions runs pytest on push/PR. README badge shows passing/failing.

## Integration tests (Postgres + Keycloak)
PowerShell:
```powershell
# Start Postgres and Keycloak
docker compose up -d postgres keycloak

# Apply the database schema (safe to rerun)
docker compose exec -T postgres psql -U guardrail -d guardrail -f /docker-entrypoint-initdb.d/schema.sql

# Run from the repository virtual environment
.\.venv\Scripts\python.exe -m pytest -q tests/test_integration.py
```

The test module loads values from `.env` when variables are not already set. The
default `.env` contains:
```text
DATABASE_URL=postgresql://guardrail:guardrail@localhost:5432/guardrail
OIDC_ISSUER=http://localhost:8080/realms/master
DB_ADAPTER=postgres
```

For a shell session without `.env`, set the variables explicitly:
```powershell
$env:DATABASE_URL="postgresql://guardrail:guardrail@localhost:5432/guardrail"
$env:OIDC_ISSUER="http://localhost:8080/realms/master"
$env:DB_ADAPTER="postgres"
```

The PostgreSQL test is skipped without `DATABASE_URL`; the Keycloak test is
skipped without `OIDC_ISSUER`. With the services and variables configured,
both tests should report passing.

Without env vars, integration tests skip and unit/eval tests still run.

Troubleshooting: if `docker compose up -d` says cannot find `dockerDesktopLinuxEngine` pipe, start Docker Desktop first, wait for Engine running, then rerun compose. Verify with `docker ps`.
PyCharm: Run > Edit Configurations > Environment variables: add DATABASE_URL and OIDC_ISSUER from `.env.example`.

## DB-backed latency UAT (Postgres + Redis, synthetic only)
Measures the evaluate path with the real Postgres store (replay/audit/outbox writes) and Redis rate limiter; reports p50/p95/p99 ms. Synthetic tenant/user/jti only, no production data. The script refuses non-local DATABASE_URL hosts unless `UAT_ALLOW_REMOTE_DB=1` (disposable UAT database only). If env/services are absent it prints a clear `SKIP:` message and exits 0.

PowerShell:
```powershell
docker compose up -d postgres redis
$env:DATABASE_URL="postgresql://guardrail:guardrail@localhost:5432/guardrail"
$env:REDIS_URL="redis://localhost:6379/0"
python evals\run_db_latency.py
```
Optional: `$env:UAT_N="500"` and `$env:UAT_WARMUP="50"` before running. Apply the aligned schema to an existing Postgres volume (safe to rerun):
```powershell
Get-Content db\schema.sql | docker compose exec -T postgres psql -U guardrail -d guardrail
```
