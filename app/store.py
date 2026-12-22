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

import json, os, sqlite3
class SQLiteStore:
    """Local dev adapter. Same port as InMemoryStore; Postgres adapter implements same methods."""
    def __init__(self, path="guardrail.db"):
        self.conn=sqlite3.connect(path, check_same_thread=False)
        self.conn.executescript("""
        create table if not exists replay_jti(tenant_id text, jti text, primary key(tenant_id,jti));
        create table if not exists audit_log(id integer primary key, tenant_id text, record text);
        create table if not exists outbox(id integer primary key, tenant_id text, event text);
        """)
    def consume_jti(self, tenant_id, jti):
        try:
            self.conn.execute("insert into replay_jti values (?,?)",(tenant_id,jti)); self.conn.commit(); return True
        except sqlite3.IntegrityError: return False
    def record_audit(self, record):
        self.conn.execute("insert into audit_log(tenant_id,record) values (?,?)",(record.get("tenant_id"),json.dumps(record))); self.conn.commit()
    def enqueue_outbox(self, event):
        self.conn.execute("insert into outbox(tenant_id,event) values (?,?)",(event.get("tenant_id"),json.dumps(event))); self.conn.commit()

def make_store():
    kind=os.getenv("DB_ADAPTER","memory").lower()
    if kind=="sqlite": return SQLiteStore(os.getenv("SQLITE_PATH","guardrail.db"))
    if kind=="postgres": raise NotImplementedError("Postgres adapter: implement same port using db/schema.sql + DATABASE_URL")
    return InMemoryStore()
