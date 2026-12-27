"""DB-backed latency UAT for the evaluate path (synthetic data only).

Measures POST /v1/guardrail/evaluate logic end to end with the real
Postgres store (replay consume + audit + outbox writes) and the real
Redis sliding-window rate limiter, instead of the logic-only in-memory
latency reported by evals/run_eval.py.

Requires DATABASE_URL and REDIS_URL (local docker compose services).
If either is missing, or the services are unreachable, prints a clear
SKIP message and exits 0 -- this is a UAT tool, not a CI gate.

Safety: synthetic tenant/user/jti values only, no production data.
Refuses non-local DATABASE_URL hosts unless UAT_ALLOW_REMOTE_DB=1,
so it cannot accidentally write UAT rows into a production database.

Usage (PowerShell):
    docker compose up -d postgres redis
    $env:DATABASE_URL="postgresql://guardrail:guardrail@localhost:5432/guardrail"
    $env:REDIS_URL="redis://localhost:6379/0"
    python evals\\run_db_latency.py

Optional: UAT_N (default 200), UAT_WARMUP (default 20).
"""
from __future__ import annotations

import json
import os
import statistics
import sys
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

REQUIRED_ENV = ("DATABASE_URL", "REDIS_URL")
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "postgres", "host.docker.internal"}


def percentile(values, p):
    """Linear-interpolation percentile. p in [0, 100]."""
    if not values:
        raise ValueError("percentile of empty values")
    if not 0 <= p <= 100:
        raise ValueError("p must be between 0 and 100")
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    rank = (len(ordered) - 1) * (p / 100)
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    frac = rank - low
    return float(ordered[low] + (ordered[high] - ordered[low]) * frac)


def missing_env(env=None):
    env = os.environ if env is None else env
    return [name for name in REQUIRED_ENV if not env.get(name)]


def is_local_database_url(database_url):
    host = urlparse(database_url).hostname
    return host in LOCAL_HOSTS


def skip_reason(env=None):
    """Return a human-readable skip reason, or None if UAT can run."""
    env = os.environ if env is None else env
    missing = missing_env(env)
    if missing:
        return (
            "SKIP: DB-backed latency UAT not run; missing env: "
            + ", ".join(missing)
            + ". Start local services (docker compose up -d postgres redis) "
            "and set DATABASE_URL and REDIS_URL. See docs/TESTING.md."
        )
    if not is_local_database_url(env["DATABASE_URL"]) and env.get(
        "UAT_ALLOW_REMOTE_DB"
    ) != "1":
        return (
            "SKIP: DATABASE_URL host is not local; refusing to write "
            "synthetic UAT rows to a possible production database. "
            "Set UAT_ALLOW_REMOTE_DB=1 only for a disposable UAT database."
        )
    return None


def _synthetic_request(i):
    from app.server import GuardrailRequest

    return GuardrailRequest(
        sub="uat-user",
        tenant_id="uat-latency",
        tool_name="issue_refund",
        allowed_tools=["issue_refund"],
        order_id="uat-order-1",
        scope_order_id="uat-order-1",
        amount_cents=400,  # below HITL threshold: allow path, all writes run
        max_amount_cents=1000,
        jti=f"uat-{uuid.uuid4().hex}",
        expires_at_epoch=2000000000,
    )


def run_latency(n=200, warmup=20):
    """Run synthetic evaluates against Postgres + Redis; return summary."""
    # Force the Postgres adapter before importing the server module,
    # whose store is created at import time.
    os.environ["DB_ADAPTER"] = "postgres"
    os.environ.pop("OIDC_ISSUER", None)  # no auth header is sent anyway

    from app import server
    from app.postgres_store import PostgresStore
    from app.ratelimit import redis_allow

    if not isinstance(server.store, PostgresStore):
        raise RuntimeError("server store is not PostgresStore; check DB_ADAPTER")

    # Same Redis sliding-window check as production, with a UAT-sized
    # limit so the default 60/min cap does not 429 the measurement.
    server.rate_allow = lambda tenant_id: redis_allow(
        tenant_id, limit=100000, window=60
    )

    allowed = 0
    errors = 0
    latencies_ms = []
    for i in range(warmup + n):
        req = _synthetic_request(i)
        start = time.perf_counter()
        try:
            result = server.evaluate(req)
            ok = bool(result.get("allowed"))
        except Exception:
            ok = False
            if i >= warmup:
                errors += 1
        elapsed_ms = (time.perf_counter() - start) * 1000
        if i >= warmup:
            latencies_ms.append(elapsed_ms)
            allowed += ok

    return {
        "mode": "db-backed evaluate (Postgres store + Redis rate limiter)",
        "synthetic_only": True,
        "n": n,
        "warmup": warmup,
        "allowed": allowed,
        "errors": errors,
        "latency_ms": {
            "p50": round(percentile(latencies_ms, 50), 3),
            "p95": round(percentile(latencies_ms, 95), 3),
            "p99": round(percentile(latencies_ms, 99), 3),
            "mean": round(statistics.fmean(latencies_ms), 3),
            "min": round(min(latencies_ms), 3),
            "max": round(max(latencies_ms), 3),
        },
    }


def main():
    reason = skip_reason()
    if reason:
        print(reason)
        return 0
    n = int(os.getenv("UAT_N", "200"))
    warmup = int(os.getenv("UAT_WARMUP", "20"))
    try:
        summary = run_latency(n=n, warmup=warmup)
    except Exception as exc:  # services configured but unreachable/down
        print(
            "SKIP: DB-backed latency UAT could not reach Postgres/Redis "
            f"({type(exc).__name__}: {exc}). Start them with: "
            "docker compose up -d postgres redis"
        )
        return 0
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
