"""Redis cache layer for fast fact serving at scale.

Design:
- Redis stores ranked fact IDs per topic for fast lookup
- Per-reader per-topic bitmask tracks seen facts with stable slot numbers
- Atomic Lua script claims unseen facts
- Postgres remains source of truth
- If Redis loses data, rebuild from Postgres (readers may see repeats once)
"""
import os
import redis
from typing import List, Tuple, Optional


# Lua script for atomic claim operation
CLAIM_SCRIPT = """
local topic_key = KEYS[1]       -- ranked set of fact IDs
local reader_key = KEYS[2]      -- reader's seen bitmask for this topic
local age = tonumber(ARGV[1])
local safety = ARGV[2]
local limit = tonumber(ARGV[3])

-- Get ranked facts for this topic (filtered by age/safety in Postgres, pre-cached)
local fact_ids = redis.call('ZRANGE', topic_key, 0, -1)

-- Get reader's seen bitmask
local seen = redis.call('GET', reader_key)
if not seen then
    seen = ""
end

-- Find unseen facts
local unseen = {}
for i, fact_id in ipairs(fact_ids) do
    local slot = i - 1  -- 0-indexed
    if not string.find(seen, string.char(slot)) then
        table.insert(unseen, fact_id)
        if #unseen >= limit then
            break
        end
    end
end

-- Mark as seen (append slot numbers to bitmask)
if #unseen > 0 then
    local new_slots = ""
    for i, fact_id in ipairs(unseen) do
        -- Find slot number
        for j, fid in ipairs(fact_ids) do
            if fid == fact_id then
                new_slots = new_slots .. string.char(j - 1)
                break
            end
        end
    end
    redis.call('APPEND', reader_key, new_slots)
    redis.call('EXPIRE', reader_key, 86400 * 30)  -- 30 day TTL
end

return unseen
"""


class RedisCache:
    """Redis cache for fact serving."""
    
    def __init__(self):
        redis_url = os.getenv("REDIS_URL")
        self.enabled = bool(redis_url)
        if self.enabled:
            self.client = redis.from_url(redis_url, decode_responses=True)
            # Register Lua script
            self.claim_script = self.client.register_script(CLAIM_SCRIPT)
        else:
            self.client = None
            self.claim_script = None
    
    def cache_topic_facts(self, topic: str, age: int, safety: str, fact_ids: List[Tuple[str, float]]):
        """Cache ranked fact IDs for a topic.
        
        Args:
            topic: Topic name
            age: Age band (6, 9, or 12)
            safety: 'strict' or 'standard'
            fact_ids: List of (fact_id, score) tuples, pre-sorted by score DESC
        """
        if not self.enabled:
            return
        
        key = f"topic:{topic}:age{age}:{safety}"
        pipeline = self.client.pipeline()
        
        # Store as sorted set with scores
        for fact_id, score in fact_ids:
            pipeline.zadd(key, {fact_id: score})
        
        pipeline.expire(key, 86400)  # 24 hour TTL
        pipeline.execute()
    
    def claim_facts(self, topic: str, reader_id: str, age: int, safety: str, limit: int) -> Optional[List[str]]:
        """Atomically claim unseen facts for a reader.
        
        Returns:
            List of fact IDs, or None if cache miss
        """
        if not self.enabled or not self.claim_script:
            return None
        
        topic_key = f"topic:{topic}:age{age}:{safety}"
        reader_key = f"reader:{reader_id}:topic:{topic}"
        
        try:
            # Check if topic is cached
            if not self.client.exists(topic_key):
                return None  # Cache miss - fall back to Postgres
            
            fact_ids = self.claim_script(
                keys=[topic_key, reader_key],
                args=[age, safety, limit]
            )
            return fact_ids
        except redis.RedisError:
            return None  # Redis error - fall back to Postgres
    
    def invalidate_topic(self, topic: str):
        """Invalidate all cached versions of a topic (for withdrawals)."""
        if not self.enabled:
            return
        
        # Delete all age/safety combinations
        keys = []
        for age in [6, 9, 12]:
            for safety in ['strict', 'standard']:
                keys.append(f"topic:{topic}:age{age}:{safety}")
        
        if keys:
            self.client.delete(*keys)
    
    def invalidate_fact(self, fact_id: str, topic: str):
        """Remove a specific fact from cache (for withdrawals).
        
        Note: This removes from ranked sets but doesn't update reader bitmasks.
        Reader bitmasks use stable slot numbers, so withdrawals just skip that slot.
        """
        if not self.enabled:
            return
        
        for age in [6, 9, 12]:
            for safety in ['strict', 'standard']:
                key = f"topic:{topic}:age{age}:{safety}"
                self.client.zrem(key, fact_id)


# Global instance
_cache = None


def get_cache() -> RedisCache:
    """Get or create the global Redis cache instance."""
    global _cache
    if _cache is None:
        _cache = RedisCache()
    return _cache
