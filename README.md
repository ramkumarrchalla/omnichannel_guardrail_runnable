# Omnichannel Commerce & Agentic Finance Guardrail Platform

A modular, hexagonal (Ports & Adapters) reference repository combining:
1. **Primary Commercial Wedge:** Pluggable Agentic MCP Policy, OBO Delegation & Finance/Refunds Guardrail Gateway (`shadow` and `enforce` modes, single-use `jti` replay protection, HITL binding, outbox/reconciliation).
2. **Expansion Foundation:** PostgreSQL + `pgvector` (384-dim `all-MiniLM-L6-v2` + FTS hybrid retrieval), domain-separated SQL migrations, and omnichannel commerce/fulfillment contracts.

## Quick Start (Tests)
```bash
pytest -q
```

## Run Demo
```bash
python scripts/demo_guardrail.py
```
