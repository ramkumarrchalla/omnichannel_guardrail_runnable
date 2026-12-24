from app.postgres_store import PostgresStore


class FakeCursor:
    def __init__(self, connection):
        self.connection = connection

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, query, params=()):
        self.connection.queries.append((query, params))
        self.result = self.connection.results.pop(0)

    def fetchone(self):
        return self.result

    def fetchall(self):
        return self.result


class FakeConnection:
    def __init__(self, results=()):
        self.results = list(results)
        self.queries = []

    def cursor(self):
        return FakeCursor(self)


def test_postgres_replay_store_uses_tenant_and_expiry(monkeypatch):
    connection = FakeConnection([("jti-1",), None])
    connect_args = []
    monkeypatch.setattr(
        "app.postgres_store.psycopg.connect",
        lambda *args, **kwargs: connect_args.append((args, kwargs)) or connection,
    )
    store = PostgresStore("postgresql://example")

    assert connect_args == [
        (("postgresql://example",), {"autocommit": True})
    ]
    assert store.consume_jti("tenant-a", "jti-1", 1_800_000_000)
    assert not store.consume_jti("tenant-b", "jti-1")

    query, params = connection.queries[0]
    assert "ON CONFLICT (tenant_id, jti)" in query
    assert params[:2] == ("tenant-a", "jti-1")
    assert params[2].tzinfo is not None
    assert connection.queries[1][1] == ("tenant-b", "jti-1", None)


def test_postgres_hitl_decision_only_updates_pending_item(monkeypatch):
    pending = {"hitl_id": "h1", "tenant_id": "tenant-a", "status": "pending"}
    approved = {**pending, "status": "approved", "reviewer": "reviewer-1"}
    connection = FakeConnection([(pending,), (approved,), None])
    monkeypatch.setattr(
        "app.postgres_store.psycopg.connect",
        lambda *args, **kwargs: connection,
    )
    store = PostgresStore("postgresql://example")

    assert store.enqueue_hitl({"hitl_id": "h1", "tenant_id": "tenant-a"}) == pending
    assert store.decide_hitl("h1", True, "reviewer-1") == approved
    assert store.decide_hitl("h1", False, "reviewer-2") is None

    assert "WHERE hitl_id = %s AND status = 'pending'" in connection.queries[1][0]
    assert connection.queries[1][1] == (
        "approved",
        "approved",
        "reviewer-1",
        "h1",
    )
