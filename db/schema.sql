create table if not exists replay_jti (tenant_id text not null, jti text not null, expires_at timestamptz not null, primary key (tenant_id, jti));
create table if not exists audit_log (id bigserial primary key, tenant_id text not null, sub text not null, tool_name text not null, decision jsonb not null, created_at timestamptz default now());
create table if not exists outbox (id bigserial primary key, tenant_id text not null, event_type text not null, payload jsonb not null, status text default 'pending', created_at timestamptz default now());
create table if not exists hitl_queue (
    hitl_id text primary key,
    tenant_id text not null,
    status text not null default 'pending' check (status in ('pending', 'approved', 'rejected')),
    item jsonb not null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
create index if not exists audit_tenant_created on audit_log(tenant_id, created_at desc);
create index if not exists hitl_tenant_created on hitl_queue(tenant_id, created_at);
