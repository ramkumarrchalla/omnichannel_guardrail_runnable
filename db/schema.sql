create table if not exists replay_jti (
  tenant_id text not null,
  jti text not null,
  expires_at timestamptz not null default (now() + interval '1 day'),
  primary key (tenant_id, jti)
);
create table if not exists audit_log (
  id bigserial primary key,
  tenant_id text not null,
  record jsonb not null,
  created_at timestamptz default now()
);
create table if not exists outbox (
  id bigserial primary key,
  tenant_id text not null,
  event jsonb not null,
  status text default 'pending',
  created_at timestamptz default now()
);
create table if not exists hitl_queue (
  hitl_id text primary key,
  tenant_id text not null,
  status text not null default 'pending',
  item jsonb not null,
  created_at timestamptz default now()
);
create index if not exists audit_tenant_created on audit_log(tenant_id, created_at desc);
create index if not exists replay_jti_expires on replay_jti(expires_at);
-- Cleanup job (run daily via cron/scheduler):
-- delete from replay_jti where expires_at < now() - interval '1 day';
