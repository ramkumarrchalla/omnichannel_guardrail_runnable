# Runbook: Reconciliation Drift & DLQ

1. Compare `ledger_entries` / `refunds` against upstream rail settlement/status reports by `external_txn_id`.
2. Quarantine malformed webhooks in `webhook_receipts` / DLQ without blocking healthy partitions.
3. Post `dispute_reserve` or compensating entries rather than mutating historical ledger rows.
