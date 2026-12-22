# Security & Compliance Boundaries

- **PCI Boundary:** No raw PAN/cardholder storage; delegate execution to upstream rails.
- **Auditability:** Link `actor_sub`, `agent_node`, `HITL approver`, `OBO jti`, outbox/ledger entries, and upstream rail reference IDs.
- **Key Rotation & Replay:** Short TTLs, dual-key rollover, atomic `consume_jti` with fail-closed behavior on store outages.
