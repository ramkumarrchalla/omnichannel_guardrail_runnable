# Runbook: Split-Brain Timeouts & JTI Revocation

1. On MCP timeout, query `get_transaction_status` using the deterministic idempotency key before retrying.
2. Record revoked JTIs in `revoked_obo_jtis` and rotate signing keys if compromise is suspected.
