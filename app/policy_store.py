from functools import lru_cache
from app.policy import POLICIES
@lru_cache(maxsize=1024)
def get_policy_cached(tenant_id, version=1):
    return POLICIES.get(tenant_id)
