# Keycloak Setup
1. `docker compose up -d`, open http://localhost:8080 admin/admin.
2. Create realm `guardrail`.
3. Create client `guardrail-api`, confidential, service accounts enabled.
4. Add user attribute tenant_id=tenant-a; mapper User Attribute -> tenant_id claim in access token.
5. Env: OIDC_ISSUER=http://localhost:8080/realms/guardrail, OIDC_AUDIENCE=guardrail-api.
6. Get token via client credentials/password grant in local test only; call POST /v1/guardrail/evaluate Bearer token.
7. Verify tenant mismatch blocks, correct tenant allows/HITL per policy.
