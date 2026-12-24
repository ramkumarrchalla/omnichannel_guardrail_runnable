# Architecture
```mermaid
flowchart LR
  Agent[AI Agent / MCP Client] --> API[FastAPI Guardrail Gateway]
  API --> Auth[OIDC IAM Keycloak/Auth0 JWKS]
  API --> Policy[Tenant Policy Layer]
  API --> Contracts[OBO Scope Contracts]
  API --> Store[(Postgres / SQLite / Memory)]
  Store --> Replay[Replay jti]
  Store --> Audit[Audit + Correlation ID]
  Store --> Outbox[Outbox Events]
  API --> HITL[HITL Queue + Admin UI]
  HITL --> Reviewer[Human Reviewer]
  API --> Stripe[Stripe Sandbox Rail]
  Eval[Eval + Mutation CI] --> Contracts
```
Flow: agent request -> auth tenant/subject -> policy amount/tool -> OBO scope order/cap/expiry -> replay consume -> allow/block/HITL -> audit/outbox -> approved refund rail.
