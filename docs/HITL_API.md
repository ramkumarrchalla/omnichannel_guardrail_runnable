# HITL API — plug into customer UI + IAM
Customers fetch and decide from their own UI; `/admin/hitl` is demo/internal only.

## IAM plug-in
Set `OIDC_ISSUER`, `OIDC_AUDIENCE`, optional `OIDC_JWKS_URL` to customer Keycloak/Okta/Auth0/Entra. Tokens verified RS256 via JWKS (iss/aud/exp). Tenant from `tenant_id` claim (fallback `azp`). Set `REQUIRE_HITL_AUTH=true` in production so queue/decide require a token. Local dev: dev JWT, auth optional unless token sent.

## Fetch queue
`GET /v1/hitl/queue` with `Authorization: Bearer <token>` returns only that tenant's items. Explicit `tenant_id` must match token tenant or 403.

## Decide
`POST /v1/hitl/{hitl_id}/decide` body `{"approved": true, "reviewer": "name"}`. Other-tenant item returns 404. Decision writes outbox event `hitl.decided` for webhook delivery.

## When HITL triggers
- Amount above tenant threshold (high refund/payment)
- Sensitive tool: payout, account change, data export
- Risky/unknown order or policy exception a human can approve
- Request explicitly sets `requires_hitl=true`

## Configure
`config/policies.yaml` per tenant: `allowed_tools`, `max_amount_cents`, `hitl_threshold_cents` (example 500 = $5). Customer IAM env: `OIDC_ISSUER`, `OIDC_AUDIENCE`, `REQUIRE_HITL_AUTH=true`. Customer UI fetches queue and posts decide. After approval, retry the action with a new `jti` and `hitl_approved=true` (replay protection: never reuse jti).
