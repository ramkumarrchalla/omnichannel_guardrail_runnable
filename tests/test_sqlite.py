from app.store import SQLiteStore
def test_sqlite_replay_audit_outbox(tmp_path):
    s=SQLiteStore(str(tmp_path/"g.db")); assert s.consume_jti("a","j1"); assert not s.consume_jti("a","j1")
    s.record_audit({"tenant_id":"a"}); s.enqueue_outbox({"tenant_id":"a"})
