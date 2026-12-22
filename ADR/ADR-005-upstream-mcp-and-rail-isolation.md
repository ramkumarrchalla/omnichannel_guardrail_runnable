# ADR-005: Upstream MCP & Rail Isolation

- **Status:** Accepted
- **Decision:** Never pass raw merchant/bank credentials or unrestricted write surfaces to agents. Normalize Stripe MCP and private bank/ACH rails behind `PaymentRailPort` with intent-derived idempotency keys and dual reference IDs (`external_txn_id`).
