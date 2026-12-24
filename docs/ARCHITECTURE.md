# Architecture
```mermaid
flowchart LR
  MCP[MCP Client / Refund Agent] --> Evaluate[POST /v1/guardrail/evaluate app/server.py]
  Evaluate --> Keycloak[Keycloak OIDC IAM JWKS]
  Evaluate --> TenantPolicy[TenantPolicy app/policy.py config/policies.yaml]
  Evaluate --> OBO[DelegatedScope enforce_obo_scope app/contracts.py]
  Evaluate --> Postgres[(PostgresStore app/postgres_store.py)]
  Evaluate --> SQLite[(SQLiteStore app/store.py)]
  Postgres --> Replay[replay_jti table]
  Postgres --> Audit[audit_log correlation_id]
  Postgres --> Outbox[outbox guardrail.evaluated / hitl.decided]
  Evaluate --> HITLQueue[HITL Queue GET /v1/hitl/queue]
  HITLQueue --> Admin[Admin UI GET /admin/hitl]
  Admin --> Decide[POST /v1/hitl/{hitl_id}/decide]
  Evaluate --> StripeRail[StripeSandboxRail app/stripe_rail.py]
  Eval[evals/run_eval.py 82 cases] --> OBO
  Mutations[evals/run_mutations.py 14/14] --> OBO
```
