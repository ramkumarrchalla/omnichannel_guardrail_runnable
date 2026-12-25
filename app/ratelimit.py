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
        # Atomic check-and-add: Lua runs as one unit on Redis, so
        # concurrent requests cannot both pass the count check.
        script = """
        redis.call('ZREMRANGEBYSCORE', KEYS[1], 0, ARGV[1] - ARGV[2])
        if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[3]) then
          return 0
        end
        redis.call('ZADD', KEYS[1], ARGV[1], ARGV[4])
        redis.call('EXPIRE', KEYS[1], ARGV[2])
        return 1
        """
        result = client.eval(
            script, 1, bucket, now, window, limit,
            f"{now}:{uuid.uuid4().hex}",
        )
        return bool(result)
    except Exception:
        return False  # fail closed for a security control


def allow(key, limit=60, window=60):
    if os.getenv("REDIS_URL"):
        return redis_allow(key, limit, window)
    return _memory_allow(key, limit, window)
