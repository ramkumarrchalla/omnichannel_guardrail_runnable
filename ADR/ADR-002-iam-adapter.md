# ADR-002: Pluggable IAMAdapter & Fail-Closed OBO Delegation

- **Status:** Accepted
- **Decision:** Abstract IAM token verification and OBO scope minting behind `IAMAdapter` (`mock_dev`, `oidc_jwks`, `entra_id`, `cognito`) with unknown providers failing closed.
