"""Redis offers candidate IDs; durable SQL history authorizes every returned fact."""
import os
import hashlib
import json
import redis

CLAIM_SCRIPT = """
local result = {}
for _, id in ipairs(redis.call('ZRANGE', KEYS[1], 0, -1)) do
    local slot = redis.call('HGET', KEYS[2], id)
    if slot and redis.call('GETBIT', KEYS[3], tonumber(slot)) == 0 then
        redis.call('SETBIT', KEYS[3], tonumber(slot), 1)
        table.insert(result, id)
        if #result >= tonumber(ARGV[1]) then break end
    end
end
return result
"""


class RedisCache:
    def __init__(self, url=None):
        url = url or os.getenv("REDIS_URL")
        self.enabled = bool(url)
        self.client = redis.from_url(url, decode_responses=True, socket_timeout=1,
                                     socket_connect_timeout=1) if url else None

    def claim_candidates(self, topic, reader, rows, seen, limit):
        """Rehydrate from SQL for every claim; flush/restart cannot erase durable history."""
        if not self.enabled:
            return None
        digest = hashlib.sha256(topic.encode()).hexdigest()
        fingerprint = hashlib.sha256(json.dumps([(r["id"], r["slot"]) for r in rows]).encode()).hexdigest()
        ranked = f"atlas:topic:{digest}:{fingerprint}"
        slots = ranked+":slots"
        history = "atlas:reader:"+hashlib.sha256((reader+"|"+topic).encode()).hexdigest()
        try:
            pipe = self.client.pipeline()
            # SQL rows already have age, safety, activity and withdrawal filters applied.
            pipe.delete(ranked,slots,history)
            for rank,row in enumerate(rows):
                pipe.zadd(ranked,{row["id"]:rank})
                pipe.hset(slots,row["id"],row["slot"])
            for row in seen:
                pipe.setbit(history,row["slot"],1)
            pipe.execute()
            return self.client.eval(CLAIM_SCRIPT,3,ranked,slots,history,limit)
        except redis.RedisError:
            return None

    def invalidate_fact(self, fact_id, topic):
        if not self.enabled:
            return
        digest = hashlib.sha256(topic.encode()).hexdigest()
        # Removing the ID never changes its SQL slot or a reader's bit position.
        for key in self.client.scan_iter(f"atlas:topic:{digest}:*"):
            if not key.endswith(":slots"):
                self.client.zrem(key,fact_id)

_cache = None


def get_cache():
    global _cache
    url = os.getenv("REDIS_URL")
    if _cache is None or getattr(_cache,"url",None) != url:
        _cache = RedisCache(url)
        _cache.url = url
    return _cache
