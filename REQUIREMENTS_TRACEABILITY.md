# Requirements Traceability Matrix (RTM)

| Req ID | Tier | ADR / Spec | Implementation | Verification | Status |
|---|---|---|---|---|---|
| REQ-SEC-01 | GUARDRAIL-MCP | ADR-002 | `app/contracts.py` | `tests/test_obo_enforcement.py` | Baseline |
| REQ-SEC-02 | GUARDRAIL-MCP | ADR-002 | `app/contracts.py`, `app/guardrail_middleware.py` | `tests/test_obo_enforcement.py`, `tests/test_guardrail_middleware.py` | Implemented |
| REQ-SEC-03 | GUARDRAIL-MCP | SPEC.md | `app/guardrail_middleware.py` | `tests/test_guardrail_middleware.py` | Implemented |
| REQ-FIN-01 | LEDGER | SPEC.md | `migrations/005_ledger_outbox_audit.sql`, `app/ports.py` | Schema & port contracts | Drafted |
| REQ-FIN-02 | LEDGER | ADR-005 | `app/ports.py` | Protocol/stub review | Drafted |
| REQ-RET-01 | CORE | SPEC.md | `migrations/002_catalog_and_vectors.sql` | Schema & benchmark plan | Drafted |
