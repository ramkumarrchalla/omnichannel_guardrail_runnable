from dataclasses import dataclass, field
# Persistence port. Production adapter: Postgres tables in db/schema.sql (replay_jti, audit_log, outbox).
@dataclass
class InMemoryStore:
    replay: set = field(default_factory=set)
    audit: list = field(default_factory=list)
    outbox: list = field(default_factory=list)
    def consume_jti(self, tenant_id, jti):
        key=(tenant_id,jti)
        if key in self.replay: return False
        self.replay.add(key); return True
    def record_audit(self, record): self.audit.append(record)
    def enqueue_outbox(self, event): self.outbox.append(event)
