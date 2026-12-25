# HITL API — plug into customer UI + IAM
Customers fetch and decide from their own UI; `/admin/hitl` is demo/internal only.

## IAM plug-in
Set `OIDC_ISSUER`, `OIDC_AUDIENCE`, optional `OIDC_JWKS_URL` to customer Keycloak/Okta/Auth0/Entra. Tokens verified RS256 via JWKS (iss/aud/exp). Tenant from `tenant_id` claim (fallback `azp`). Set `REQUIRE_HITL_AUTH=true` in production so queue/decide require a token. Local dev: dev JWT, auth optional unless token sent.

## Fetch queue
`GET /v1/hitl/queue` with `Authorization: Bearer <token>` returns only that tenant's items. Explicit `tenant_id` must match token tenant or 403.

## Decide
`POST /v1/hitl/{hitl_id}/decide` body `{"approved": true, "reviewer": "name"}`. Other-tenant item returns 404. Decision writes outbox event `hitl.decided` for webhook delivery.
