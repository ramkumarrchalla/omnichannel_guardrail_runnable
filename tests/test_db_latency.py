import pytest

from evals.run_db_latency import (
    is_local_database_url,
    main,
    missing_env,
    percentile,
    skip_reason,
)


def test_percentile_known_values():
    values = [10, 20, 30, 40, 50]
    assert percentile(values, 0) == 10
    assert percentile(values, 50) == 30
    assert percentile(values, 100) == 50
    assert percentile(values, 95) == pytest.approx(48.0)
    assert percentile([7], 99) == 7


def test_percentile_rejects_bad_input():
    with pytest.raises(ValueError):
        percentile([], 50)
    with pytest.raises(ValueError):
        percentile([1, 2], 101)


def test_missing_env_lists_both():
    assert missing_env({}) == ["DATABASE_URL", "REDIS_URL"]
    assert missing_env({"DATABASE_URL": "x"}) == ["REDIS_URL"]
    assert missing_env({"DATABASE_URL": "x", "REDIS_URL": "y"}) == []


def test_skip_when_env_absent():
    reason = skip_reason({})
    assert reason.startswith("SKIP:")
    assert "DATABASE_URL" in reason and "REDIS_URL" in reason
    assert "docker compose up -d postgres redis" in reason


def test_skip_refuses_remote_database():
    env = {
        "DATABASE_URL": "postgresql://u:p@prod.example.com:5432/guardrail",
        "REDIS_URL": "redis://localhost:6379/0",
    }
    reason = skip_reason(env)
    assert reason.startswith("SKIP:")
    assert "UAT_ALLOW_REMOTE_DB" in reason
    env["UAT_ALLOW_REMOTE_DB"] = "1"
    assert skip_reason(env) is None


def test_local_database_hosts():
    assert is_local_database_url("postgresql://guardrail:guardrail@localhost:5432/guardrail")
    assert is_local_database_url("postgresql://guardrail:guardrail@127.0.0.1:5432/guardrail")
    assert is_local_database_url("postgresql://guardrail:guardrail@postgres:5432/guardrail")
    assert not is_local_database_url("postgresql://u:p@db.example.com:5432/guardrail")


def test_main_skips_cleanly_without_services(monkeypatch, capsys):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)
    assert main() == 0
    assert "SKIP:" in capsys.readouterr().out
