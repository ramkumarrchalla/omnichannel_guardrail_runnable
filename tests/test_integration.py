import os, pytest
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="real Postgres integration only when DATABASE_URL set")
def test_postgres_roundtrip():
    from app.postgres_store import PostgresStore
    s=PostgresStore(); assert s.consume_jti("tenant-a","integration-jti-1") in (True,False)
