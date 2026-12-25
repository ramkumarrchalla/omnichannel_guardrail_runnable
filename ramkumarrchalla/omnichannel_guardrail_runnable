from app.ratelimit import redis_allow


class FakePipe:
    def __init__(self, client):
        self.client = client
        self.ops = []

    def zremrangebyscore(self, *a):
        self.ops.append(("zrem", a))
        return self

    def zcard(self, *a):
        self.ops.append(("zcard", a))
        return self

    def zadd(self, *a):
        self.ops.append(("zadd", a))
        return self

    def expire(self, *a):
        self.ops.append(("expire", a))
        return self

    def execute(self):
        out = []
        for op, args in self.ops:
            if op == "zcard":
                out.append(len(self.client.members))
            elif op == "zadd":
                self.client.members.update(args[1])
                out.append(1)
            else:
                out.append(0)
        return out


class FakeRedis:
    def __init__(self):
        self.members = {}

    def time(self):
        return (1000, 0)

    def pipeline(self):
        return FakePipe(self)

    def eval(self, script, numkeys, bucket, now, window, limit, member):
        # Mirror the Lua script: prune, check, add only if allowed.
        self.members = {m: t for m, t in self.members.items()
                        if t > now - window}
        if len(self.members) >= limit:
            return 0
        self.members[member] = now
        return 1


def test_redis_rate_limit_blocks_over_limit_without_recording():
    fake = FakeRedis()
    assert redis_allow("tenant-a", limit=2, window=60, client=fake)
    assert redis_allow("tenant-a", limit=2, window=60, client=fake)
    assert not redis_allow("tenant-a", limit=2, window=60, client=fake)
    assert len(fake.members) == 2


def test_redis_rate_limit_fails_closed():
    class Down:
        def time(self):
            raise RuntimeError("down")

    assert not redis_allow("tenant-a", client=Down())
