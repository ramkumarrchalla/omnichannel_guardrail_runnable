# Cloud deployment adapters
One codebase, cloud-specific config only.
- AWS: ECS/Fargate or Lambda container, RDS Postgres, Cognito/Auth0/Keycloak OIDC, Secrets Manager.
- GCP: Cloud Run, Cloud SQL Postgres, Identity Platform/Auth0/Keycloak OIDC, Secret Manager.
- Azure: Container Apps, Azure Database for PostgreSQL, Entra ID/Auth0/Keycloak OIDC, Key Vault.
Env: DATABASE_URL, OIDC_ISSUER, OIDC_AUDIENCE, DB_ADAPTER=postgres.
