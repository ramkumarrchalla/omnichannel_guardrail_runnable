import base64, hashlib, hmac, json, time
# Dev-only HS256 JWT adapter. Production: replace with OIDC JWKS verification (iss/aud/exp, RS256).
SECRET = b"dev-only-change-me"
def _b64d(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
def verify_bearer(token: str) -> dict:
    try:
        h,p,sig = token.split(".")
        expected = hmac.new(SECRET, f"{h}.{p}".encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _b64d(sig)): raise ValueError("bad signature")
        claims = json.loads(_b64d(p))
    except Exception as e: raise ValueError("invalid token") from e
    if claims.get("exp",0) <= int(time.time()): raise ValueError("expired token")
    if not claims.get("sub") or not claims.get("tenant_id"): raise ValueError("missing sub/tenant_id")
    return claims
def mint_dev_token(sub="u1", tenant_id="tenant-a", ttl=3600):
    def b64(x): return base64.urlsafe_b64encode(x).rstrip(b"=").decode()
    h=b64(json.dumps({"alg":"HS256","typ":"JWT"}).encode()); p=b64(json.dumps({"sub":sub,"tenant_id":tenant_id,"exp":int(time.time())+ttl}).encode())
    sig=b64(hmac.new(SECRET,f"{h}.{p}".encode(),hashlib.sha256).digest()); return f"{h}.{p}.{sig}"
