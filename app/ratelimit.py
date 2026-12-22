import time,collections
_hits=collections.defaultdict(list)
def allow(key,limit=60,window=60):
 now=time.time(); _hits[key]=[t for t in _hits[key] if now-t<window]
 if len(_hits[key])>=limit: return False
 _hits[key].append(now); return True
