"""Per-tenant rate limiting.

Default: in-process sliding window (local/dev, single instance).
Production: set REDIS_URL for a shared Redis sliding window across
instances. Use regional Redis per region; enforcement is fail-closed
if Redis is configured but unavailable.
"""
import collections
import os
import time
import uuid

_hits = collections.defaultdict(list)
_redis_client = None


def _memory_allow(key, limit, window):
    now = time.time()
    _hits[key] = [t for t in _hits[key] if now - t < window]
    if len(_hits[key]) >= limit:
        return False
    _hits[key].append(now)
    return True


def redis_allow(key, limit=60, window=60, client=None):
    """Redis sliding window. Only records the hit when allowed."""
    if client is None:
        global _redis_client
        if _redis_client is None:
            import redis

            _redis_client = redis.Redis.from_url(os.environ["REDIS_URL"])
        client = _redis_client
    try:
        now = client.time()[0]
        bucket = f"ratelimit:{key}"
        pipe = client.pipeline()
        pipe.zremrangebyscore(bucket, 0, now - window)
        pipe.zcard(bucket)
        _, count = pipe.execute()
        if count >= limit:
            return False
        pipe = client.pipeline()
        pipe.zadd(bucket, {f"{now}:{uuid.uuid4().hex}": now})
        pipe.expire(bucket, window)
        pipe.execute()
        return True
    except Exception:
        return False  # fail closed for a security control


def allow(key, limit=60, window=60):
    if os.getenv("REDIS_URL"):
        return redis_allow(key, limit, window)
    return _memory_allow(key, limit, window)
