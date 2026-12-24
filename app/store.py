from dataclasses import dataclass, field
# Persistence port. Production adapter: Postgres tables in db/schema.sql (replay_jti, audit_log, outbox).
@dataclass
class InMemoryStore:
    replay: set = field(default_factory=set)
    audit: list = field(default_factory=list)
    outbox: list = field(default_factory=list)
    hitl_queue: list = field(default_factory=list)
    def consume_jti(self, tenant_id, jti, expires_at_epoch=None):
        key=(tenant_id,jti)
        if key in self.replay: return False
        self.replay.add(key); return True
    def record_audit(self, record): self.audit.append(record)
    def enqueue_outbox(self, event): self.outbox.append(event)
    def enqueue_hitl(self, item):
        item={**item,'status':'pending'}; self.hitl_queue.append(item); return item
    def list_hitl(self, tenant_id=None):
        return [i for i in self.hitl_queue if tenant_id is None or i.get('tenant_id')==tenant_id]
    def decide_hitl(self, hitl_id, approved, reviewer):
        for i in self.hitl_queue:
            if i.get('hitl_id')==hitl_id and i.get('status')=='pending':
                i['status']='approved' if approved else 'rejected'; i['reviewer']=reviewer; return i
        return None

import json, os, sqlite3
class SQLiteStore:
    """Local dev adapter. Same port as InMemoryStore; Postgres adapter implements same methods."""
    def __init__(self, path="guardrail.db"):
        self.conn=sqlite3.connect(path, check_same_thread=False)
        self.conn.executescript("""
        create table if not exists replay_jti(tenant_id text, jti text, primary key(tenant_id,jti));
        create table if not exists audit_log(id integer primary key, tenant_id text, record text);
        create table if not exists outbox(id integer primary key, tenant_id text, event text);
        create table if not exists hitl_queue(hitl_id text primary key, tenant_id text, status text, item text);
        """)
    def consume_jti(self, tenant_id, jti, expires_at_epoch=None):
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
    if kind=="postgres":
        from app.postgres_store import PostgresStore
        return PostgresStore()
    return InMemoryStore()

# SQLite HITL methods attached for adapter parity
def _sqlite_enqueue_hitl(self, item):
    item={**item,'status':'pending'}
    self.conn.execute("insert or replace into hitl_queue values (?,?,?,?)",(item['hitl_id'],item.get('tenant_id'),'pending',json.dumps(item))); self.conn.commit(); return item
def _sqlite_list_hitl(self, tenant_id=None):
    rows=self.conn.execute("select item from hitl_queue where (? is null or tenant_id=?)",(tenant_id,tenant_id)).fetchall()
    return [json.loads(r[0]) for r in rows]
def _sqlite_decide_hitl(self, hitl_id, approved, reviewer):
    row=self.conn.execute("select item from hitl_queue where hitl_id=? and status='pending'",(hitl_id,)).fetchone()
    if not row: return None
    item=json.loads(row[0]); item['status']='approved' if approved else 'rejected'; item['reviewer']=reviewer
    self.conn.execute("update hitl_queue set status=?, item=? where hitl_id=?",(item['status'],json.dumps(item),hitl_id)); self.conn.commit(); return item
SQLiteStore.enqueue_hitl=_sqlite_enqueue_hitl
SQLiteStore.list_hitl=_sqlite_list_hitl
SQLiteStore.decide_hitl=_sqlite_decide_hitl
