create table if not exists replay_jti (
  tenant_id text not null,
  jti text not null,
  expires_at timestamptz not null default (now() + interval '1 day'),
  primary key (tenant_id, jti)
);
create table if not exists audit_log (
  id bigserial primary key,
  tenant_id text not null,
  sub text,
  tool_name text,
  decision jsonb,
  record jsonb,
  created_at timestamptz default now()
);
create table if not exists outbox (
  id bigserial primary key,
  tenant_id text not null,
  event_type text,
  payload jsonb,
  event jsonb,
  status text default 'pending',
  created_at timestamptz default now()
);
create table if not exists hitl_queue (
  hitl_id text primary key,
  tenant_id text not null,
  status text not null default 'pending',
  item jsonb not null,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);
-- Align existing volumes created from older schema revisions.
alter table audit_log add column if not exists sub text;
alter table audit_log add column if not exists tool_name text;
alter table audit_log add column if not exists decision jsonb;
alter table outbox add column if not exists event_type text;
alter table outbox add column if not exists payload jsonb;
alter table hitl_queue add column if not exists updated_at timestamptz default now();
create index if not exists audit_tenant_created on audit_log(tenant_id, created_at desc);
create index if not exists replay_jti_expires on replay_jti(expires_at);
-- Cleanup job (run daily via cron/scheduler):
-- delete from replay_jti where expires_at < now() - interval '1 day';
