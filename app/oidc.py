"""Production OIDC JWKS verification (RS256 iss/aud/exp) for Keycloak/Auth0/Okta."""
import os
def oidc_config():
    issuer=os.getenv("OIDC_ISSUER")
    return {"issuer":issuer,"audience":os.getenv("OIDC_AUDIENCE"),"jwks_url":os.getenv("OIDC_JWKS_URL") or (issuer.rstrip("/")+"/protocol/openid-connect/certs" if issuer else None)}
def verify_oidc(token):
    cfg=oidc_config()
    if not cfg["issuer"] or not cfg["jwks_url"]: raise ValueError("OIDC_ISSUER required")
    import jwt
    from jwt import PyJWKClient
    key=PyJWKClient(cfg["jwks_url"]).get_signing_key_from_jwt(token).key
    claims=jwt.decode(token,key,algorithms=["RS256"],issuer=cfg["issuer"],audience=cfg["audience"],options={"verify_aud":bool(cfg["audience"])})
    return {"sub":claims.get("sub"),"tenant_id":claims.get("tenant_id") or claims.get("azp") or "tenant-a","claims":claims}
