# Omnichannel Commerce & Agentic Finance Guardrail Platform

![CI](https://github.com/ramkumarrchalla/omnichannel_guardrail_runnable/actions/workflows/ci.yml/badge.svg)

A modular, hexagonal (Ports & Adapters) platform combining:

1. **Primary Commercial Wedge:** Pluggable Agentic MCP Policy, OBO Delegation & Finance/Refunds Guardrail Gateway (`shadow` and `enforce` modes, single-use `jti` replay protection, HITL binding, outbox/reconciliation).
2. **Expansion Foundation:** PostgreSQL + `pgvector` (384-dim `all-MiniLM-L6-v2` + FTS hybrid retrieval), domain-separated SQL migrations, and omnichannel commerce/fulfillment contracts.

## Why this exists
AI agents can call tools that move money. A refund, payout, or order change needs identity delegation, policy checks, replay protection, human approval for risky actions, and reconciliation. This is a runnable guardrail gateway for agentic finance and commerce.

## Architecture
```mermaid
flowchart LR
  Agent[AI Agent / MCP Client] --> Gateway[Guardrail Gateway]
  Gateway --> Policy[Policy Engine]
  Gateway --> IAM[IAM / OBO Delegation]
  Gateway --> Replay[Replay Store - single-use jti]
  Gateway --> HITL[Human Approval]
  Gateway --> Orchestrator[Refund Orchestrator]
  Orchestrator --> Rails[Payment / Commerce Rails]
  Orchestrator --> Outbox[Outbox + Reconciliation]
  Gateway --> Audit[Audit Log]
  Commerce[Omnichannel Commerce] --> DB[(PostgreSQL + pgvector)]
  DB --> Retrieval[Hybrid Retrieval]
```

## Guardrail flow
1. Agent requests tool action, e.g. refund.
2. Gateway verifies delegated identity (OBO) and policy.
3. Single-use `jti` prevents replay.
4. Risky actions bind to HITL approval.
5. Orchestrator executes through rails adapter.
6. Outbox/reconciliation records outcome and drift.

Modes: `shadow` logs without enforcing; `enforce` blocks violations.

## Threat model
| Threat | Control |
|---|---|
| Replay | Single-use `jti` |
| Agent exceeds authority | OBO + policy |
| Prompt injection refund | Policy outside model, HITL |
| Duplicate refund | Idempotency, outbox, reconciliation |
| Audit gaps | Audit/outbox records |

## Quick Start
```bash
PYTHONPATH=. pytest -q
PYTHONPATH=. python scripts/demo_guardrail.py
```

## Evaluation roadmap
Guardrail eval dataset allow/block/HITL, held-out split, pass/false-allow/false-block/HITL rates, latency, trajectory evaluation, CI gate on false-allow regression.

## Product roadmap
Real OIDC/OAuth2 IAM adapter, real payment rail, policy DSL/admin UI, multi-tenant permission-aware retrieval, observability traces/metrics/cost.

## Evaluation results
60 guardrail cases, 40 train / 20 held-out test. Held-out: pass rate 1.00, false-allow 0.00, false-block 0.00, HITL rate 0.10, avg latency 0.012 ms/case (local run, 2026-12-22).
