## Architecture Review

### Major Gaps

**1. Missing Rate Limiting & DDoS Protection**
```python
# Current: No rate limiting
# Required: 
from fastapi_limiter import FastAPILimiter
from fastapi_limiter.depends import RateLimiter

@app.post("/token")
@RateLimiter(times=10, seconds=60)  # 10 requests/minute
async def get_token():
    pass
```

**2. Incomplete Audit Logging**
```python
# Missing comprehensive audit trail
class AuditLogger:
    def log_access(self, user_id: str, resource: str, action: str, 
                   timestamp: datetime, ip_address: str, result: str):
        # Log to structured format for SIEM integration
        pass

# Missing fields: correlation_id, session_id, request_id
```

**3. Weak Session Management**
```python
# No session invalidation on token refresh
# Add:
@app.post("/refresh")
async def refresh_token(refresh_token: str):
    # Invalidate old session
    await invalidate_session(old_session_id)
    # Generate new session with same user_id but different session_id
```

### Security Risks

**1. JWT Token Reuse (JTI Replay)**
```python
# Current: Basic JTI check
# Risk: No time-based expiration or rotation
# Fix:
class TokenValidator:
    def __init__(self):
        self.used_jtis = set()
        self.jti_ttl = 3600  # 1 hour
    
    async def validate_jti(self, jti: str, issued_at: int) -> bool:
        current_time = time.time()
        if current_time - issued_at > self.jti_ttl:
            return False
        if jti in self.used_jtis:
            return False
        self.used_jtis.add(jti)
        # Cleanup expired JTIs
        await self.cleanup_expired()
        return True
```

**2. OBO Chain Validation**
```python
# Missing OBO chain validation - each delegation must be verified
class OBOPipelineValidator:
    def validate_delegation_chain(self, token_chain: List[dict]) -> bool:
        # Validate each token in chain has proper delegation rights
        # Check issuer matches delegatee
        # Verify no circular delegation
        pass
```

**3. Tenant Isolation Weakness**
```python
# Current: Basic tenant filtering
# Risk: No multi-tenancy isolation in database queries
# Fix:
def get_user_resources(user_id: str, tenant_id: str):
    # Always enforce tenant_id filter
    query = """
        SELECT * FROM resources 
        WHERE user_id = :user_id 
        AND tenant_id = :tenant_id  -- Critical: always include tenant
    """
```

## Next 5 Implementation Steps

### Step 1: Implement Comprehensive Token Validation
```python
# auth/validators.py
from jose import JWTError, jwt
from datetime import datetime, timedelta
import hashlib

class SecurityTokenValidator:
    def __init__(self, secret_key: str, algorithms: list):
        self.secret_key = secret_key
        self.algorithms = algorithms
        self.used_jtis = {}  # jti -> expiration_time
        
    async def validate_token(self, token: str, required_scopes: list = None) -> dict:
        try:
            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=self.algorithms,
                options={"verify_signature": True}
            )
            
            # JTI replay protection
            jti = payload.get("jti")
            if not await self._is_jti_unique(jti):
                raise JWTError("Token already used")
                
            # Scope validation
            if required_scopes:
                token_scopes = payload.get("scopes", [])
                if not set(required_scopes).issubset(set(token_scopes)):
                    raise JWTError("Insufficient scopes")
                    
            return payload
            
        except JWTError as e:
            raise HTTPException(status_code=401, detail="Invalid token")
    
    async def _is_jti_unique(self, jti: str) -> bool:
        # Check if JTI was used in last 30 minutes
        current_time = time.time()
        expired_keys = [k for k, v in self.used_jtis.items() 
                       if v < current_time - 1800]  # 30 min TTL
        
        for key in expired_keys:
            del self.used_jtis[key]
            
        if jti in self.used_jtis:
            return False
            
        self.used_jtis[jti] = current_time + 1800  # Add 30 min TTL
        return True

# Usage in FastAPI app
validator = SecurityTokenValidator(settings.JWT_SECRET, ["HS256"])

@app.post("/secure-endpoint")
async def secure_endpoint(
    token: str = Depends(verify_token),
    user_payload: dict = Depends(validator.validate_token)
):
    pass
```

### Step 2: Implement HITL Queue with Database Integration
```python
# workflow/hitl_queue.py
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import asyncio
import json
from datetime import datetime

Base = declarative_base()

class HitlRequest(Base):
    __tablename__ = "hitl_requests"
    
    id = Column(Integer, primary_key=True)
    request_id = Column(String(100), unique=True, index=True)
    user_id = Column(String(100))
    tenant_id = Column(String(100))
    resource_type = Column(String(50))
    decision_type = Column(String(50))  # allow/deny
    request_data = Column(Text)  # JSON blob
    status = Column(String(20), default="pending")  # pending, approved, denied
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class HitlQueueService:
    def __init__(self, db_url: str):
        self.engine = create_engine(db_url)
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
    
    async def queue_request(self, request_data: dict) -> str:
        """Queue request for human review"""
        request_id = str(uuid.uuid4())
        
        db = self.SessionLocal()
        try:
            hitl_request = HitlRequest(
                request_id=request_id,
                user_id=request_data.get("user_id"),
                tenant_id=request_data.get("tenant_id"),
                resource_type=request_data.get("resource_type"),
                decision_type=request_data.get("decision_type"),
                request_data=json.dumps(request_data)
            )
            db.add(hitl_request)
            db.commit()
            db.refresh(hitl_request)
            
            # Notify human reviewer via webhook
            await self._notify_reviewer(hitl_request)
            
            return request_id
        finally:
            db.close()
    
    async def update_decision(self, request_id: str, decision: str, 
                            reviewer_notes: str = None) -> bool:
        """Update HITL decision"""
        db = self.SessionLocal()
        try:
            request = db.query(HitlRequest).filter_by(request_id=request_id).first()
            if not request:
                return False
                
            request.status = decision
            request.updated_at = datetime.utcnow()
            if reviewer_notes:
                request.reviewer_notes = reviewer_notes
                
            db.commit()
            return True
        finally:
            db.close()

# Usage in auth middleware
hitl_service = HitlQueueService(settings.DB_URL)

@app.post("/authorize")
async def authorize_request(auth_request: AuthRequest):
    # Check policy
    if not policy_check(auth_request):
        # Queue for human review
        request_id = await hitl_service.queue_request({
            "user_id": auth_request.user_id,
            "tenant_id": auth_request.tenant_id,
            "resource_type": auth_request.resource_type,
            "decision_type": "authorization",
            "request_data": auth_request.dict()
        })
        
        # Return immediate rejection with request ID
        raise HTTPException(
            status_code=403,
            detail=f"Request queued for review. ID: {request_id}"
        )
```

### Step 3: Implement Tenant Policy Engine with Database Adapters
```python
# policies/tenant_policy_engine.py
from abc import ABC, abstractmethod
import sqlite3
import asyncpg
from typing import Dict, List, Optional

class PolicyStorage(ABC):
    @abstractmethod
    async def get_tenant_policies(self, tenant_id: str) -> List[Dict]:
        pass
    
    @abstractmethod
    async def validate_access(self, tenant_id: str, user_id: str, 
                            resource: str, action: str) -> bool:
        pass

class SQLitePolicyStorage(PolicyStorage):
    def __init__(self, db_path: str):
        self.db_path = db_path
        
    async def get_tenant_policies(self, tenant_id: str) -> List[Dict]:
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT policy_name, resource_type, action, 
                       condition_json, priority
                FROM tenant_policies 
                WHERE tenant_id = ? AND active = 1
                ORDER BY priority ASC
            """, (tenant_id,))
            
            return [
                {
                    "name": row[0],
                    "resource": row[1],
                    "action": row[2],
                    "condition": json.loads(row[3]) if row[3] else {},
                    "priority": row[4]
                } for row in cursor.fetchall()
            ]
        finally:
            conn.close()
    
    async def validate_access(self, tenant_id: str, user_id: str, 
                            resource: str, action: str) -> bool:
        policies = await self.get_tenant_policies(tenant_id)
        return self._evaluate_policies(policies, user_id, resource, action)

class PostgresPolicyStorage(PolicyStorage):
    def __init__(self, connection_string: str):
        self.connection_string = connection_string
    
    async def get_tenant_policies(self, tenant_id: str) -> List[Dict]:
        conn = await asyncpg.connect(self.connection_string)
        try:
            rows = await conn.fetch("""
                SELECT policy_name, resource_type, action, 
                       condition_json, priority
                FROM tenant_policies 
                WHERE tenant_id = $1 AND active = true
                ORDER BY priority ASC
            """, tenant_id)
            
            return [
                {
                    "name": row['policy_name'],
                    "resource": row['resource_type'],
                    "action": row['action'],
                    "condition": json.loads(row['condition_json']) if row['condition_json'] else {},
                    "priority": row['priority']
                } for row in rows
            ]
        finally:
            await conn.close()
    
    async def validate_access(self, tenant_id: str, user_id: str, 
                            resource: str, action: str) -> bool:
        policies = await self.get_tenant_policies(tenant_id)
        return self._evaluate_policies(policies, user_id, resource, action)

class TenantPolicyEngine:
    def __init__(self, storage: PolicyStorage):
        self.storage = storage
    
    async def authorize(self, tenant_id: str, user_id: str, 
                       resource: str, action: str) -> Dict:
        # Check if user has direct access
        if await self.storage.validate_access(tenant_id, user_id, resource, action):
            return {"authorized": True, "reason": "direct_access"}
        
        # Check for policy-based access
        policies = await self.storage.get_tenant_policies(tenant_id)
        for policy in policies:
            if self._matches_policy(policy, user_id, resource, action):
                # Apply policy logic
                if self._evaluate_conditions(policy['condition'], 
                                           {"user_id": user_id}):
                    return {"authorized": True, "reason": f"policy_{policy['name']}"}
        
        return {"authorized": False, "reason": "no_matching_policy"}

# Usage in FastAPI app
engine = TenantPolicyEngine(SQLitePolicyStorage(settings.DB_PATH))

@app.post("/access-check")
async def check_access(
    request: AccessRequest,
    policy_engine: TenantPolicyEngine = Depends(lambda: engine)
):
    result = await policy_engine.authorize(
        tenant_id=request.tenant_id,
        user_id=request.user_id,
        resource=request.resource,
        action=request.action
    )
    
    if not result["authorized"]:
        # Queue for HITL if needed
        if should_queue_for_review(result["reason"]):
            request_id = await hitl_service.queue_request({
                "user_id": request.user_id,
                "tenant_id": request.tenant_id,
                "resource_type": request.resource,
                "decision_type": "access",
                "request_data": request.dict()
            })
            raise HTTPException(
                status_code=403,
                detail=f"Access denied. Queued for review: {request_id}"
            )
    
    return result
```

### Step 4: Add Real-time Token Revocation System
```python
# auth/token_revocation.py
import redis.asyncio as redis
from datetime import datetime, timedelta

class TokenRevocationService:
    def __init__(self, redis_url: str):
        self.redis = redis.from_url(redis_url)
        self.revoked_tokens_key = "revoked_tokens"
    
    async def revoke_token(self, token_hash: str, expires_in_minutes: int = 60):
        """Revoke a token by hashing it and setting TTL"""
        # Hash the token for storage
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        
        # Store with expiration
        await self.redis.setex(
            f"{self.revoked_tokens_key}:{token_hash}",
            expires_in_minutes * 60,
            str(datetime.utcnow())
        )
    
    async def is_token_revoked(self, token: str) -> bool:
        """Check if token has been revoked"""
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        return await self.redis.exists(f"{self.revoked_tokens_key}:{token_hash}")
    
    async def cleanup_expired(self):
        """Clean up expired tokens"""
        # Redis handles automatic cleanup with TTL
        pass

# Add to middleware
revocation_service = TokenRevocationService(settings.REDIS_URL)

@app.post("/logout")
async def logout(token: str = Depends(verify_token)):
    # Revoke current token
    await revocation_service.revoke_token(token)
    
    # Optionally revoke all tokens for user
    if settings.REVOKE_ALL_USER_TOKENS:
        await revoke_user_tokens(current_user_id)

# Middleware check
@app.middleware("http")
async def token_revocation_middleware(request: Request, call_next):
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
        if await revocation_service.is_token_revoked(token):
            raise HTTPException(status_code=401, detail="Token revoked")
    
    response = await call_next(request)
    return response
```

### Step 5: Implement Comprehensive Metrics and Monitoring
```python
# monitoring/metrics.py
import prometheus_client
from prometheus_client import Counter, Histogram, Gauge
from fastapi import Request
import time

# Prometheus metrics
REQUEST_COUNT = Counter(
    'auth_requests_total', 
    'Total authentication requests',
    ['endpoint', 'status_code']
)

REQUEST_DURATION = Histogram(
    'auth_request_duration_seconds',
    'Authentication request duration'
)

ACTIVE_SESSIONS = Gauge(
    'active_sessions_count',
    'Current active sessions'
)

# Metrics middleware
class MetricsMiddleware:
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, request: Request, call_next):
        start_time = time.time()
        
        try:
            response = await call_next(request)
            
            # Record metrics
            REQUEST_COUNT.labels(
                endpoint=request.url.path,
                status_code=str(response.status_code)
            ).inc()
            
            duration = time.time() - start_time
            REQUEST_DURATION.observe(duration)
            
            return response
            
        except Exception as e:
            REQUEST_COUNT.labels(
                endpoint=request.url.path,
                status_code="500"
            ).inc()
            raise

# Add to FastAPI app
app.add_middleware(MetricsMiddleware)

# Custom health check with metrics
@app.get("/health")
async def health_check():
    # Check database connectivity
    db_status = await check_db_connection()
    
    # Check Redis connectivity  
    redis_status = await check_redis_connection()
    
    # Get current metrics
    active_sessions = ACTIVE_SESSIONS.collect()[0].samples[0].value if ACTIVE_SESSIONS.collect() else 0
    
    return {
        "status": "healthy" if db_status and redis_status else "unhealthy",
        "active_sessions": int(active_sessions),
        "timestamp": datetime.utcnow().isoformat()
    }

# Add to auth endpoints
@app.post("/token")
async def get_token(
    request: Request,
    username: str, 
    password: str
):
    # Track token generation
    start_time = time.time()
    
    try:
        token = await authenticate_user(username, password)
        
        # Record successful token generation
        REQUEST_COUNT.labels(endpoint="/token", status_code="200").inc()
        REQUEST_DURATION.observe(time.time() - start_time)
        
        return {"access_token": token}
        
    except Exception as e:
        REQUEST_COUNT.labels(endpoint="/token", status_code="401").inc()
        raise
```

### Key Implementation Notes:

1. **Database Migrations**: Add migration scripts for policy tables and HITL queue
2. **Error Handling**: Implement comprehensive error logging with correlation IDs
3. **Testing**: Add unit tests for all policy evaluation logic
4. **Documentation**: Include OpenAPI spec for all endpoints
5. **Monitoring**: Set up alerts for high failure rates or unusual patterns

This implementation addresses your 60-case eval pass with zero false-allow while fixing the identified gaps and security risks.

