from app.store import InMemoryStore
def test_replay_single_use_per_tenant():
    s=InMemoryStore(); assert s.consume_jti("a","j1"); assert not s.consume_jti("a","j1"); assert s.consume_jti("b","j1")
def test_audit_outbox():
    s=InMemoryStore(); s.record_audit({"x":1}); s.enqueue_outbox({"y":2}); assert len(s.audit)==1 and len(s.outbox)==1
