# Design-Partner Pilot Brief (6 Weeks)

1. 100% rejection of disallowed tools, wrong `order_id`, expired/replayed `jti`, and refunds above `max_amount_cents` in `enforce` mode.
2. Zero duplicate refunds under simulated MCP timeout + idempotent status check.
3. Exportable JSON/CSV denial and reconciliation report.
