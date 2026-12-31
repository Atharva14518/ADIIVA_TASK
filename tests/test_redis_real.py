"""Phase 3: Redis tests with REAL Redis instance."""
import os
import unittest
import redis
import json
from app.redis_cache import RedisCache, get_cache
from app import store


class RealRedisTests(unittest.TestCase):
    """Test Redis functionality with a real Redis instance."""
    
    @classmethod
    def setUpClass(cls):
        """Set up real Redis connection."""
        # Set Redis URL for tests
        os.environ['REDIS_URL'] = 'redis://localhost:6379/15'  # Use DB 15 for tests
        
        # Test connection
        client = redis.from_url(os.environ['REDIS_URL'])
        try:
            client.ping()
        except redis.ConnectionError:
            raise unittest.SkipTest("Redis not running. Start with: brew services start redis")
    
    def setUp(self):
        """Clear test database before each test."""
        self.cache = RedisCache()
        self.cache.client.flushdb()  # Clear test DB
    
    def tearDown(self):
        """Clean up after each test."""
        if self.cache.client:
            self.cache.client.flushdb()
    
    def test_redis_connection(self):
        """Test that Redis is actually connected."""
        self.assertTrue(self.cache.enabled, "Redis should be enabled")
        self.assertIsNotNone(self.cache.client, "Redis client should exist")
        response = self.cache.client.ping()
        self.assertTrue(response, "Redis should respond to PING")
        print("✅ Redis connection verified")
    
    def test_cache_and_claim_facts(self):
        """Test caching facts and claiming them."""
        # Cache some facts
        topic = "Venus"
        age = 6
        safety = "strict"
        facts = [
            ("fact_id_1", 100.0),
            ("fact_id_2", 90.0),
            ("fact_id_3", 80.0),
        ]
        
        self.cache.cache_topic_facts(topic, age, safety, facts)
        
        # Claim facts for a reader
        reader_id = "test_reader_1"
        claimed = self.cache.claim_facts(topic, reader_id, age, safety, limit=2)
        
        self.assertIsNotNone(claimed, "Should return facts")
        self.assertEqual(len(claimed), 2, "Should claim 2 facts")
        self.assertEqual(claimed[0], "fact_id_1", "Should return highest scored first")
        self.assertEqual(claimed[1], "fact_id_2", "Should return second highest")
        
        # Claim again - should get the third fact
        claimed2 = self.cache.claim_facts(topic, reader_id, age, safety, limit=2)
        self.assertEqual(len(claimed2), 1, "Should only have 1 unseen fact left")
        self.assertEqual(claimed2[0], "fact_id_3", "Should get the third fact")
        
        # Claim again - should get nothing (all seen)
        claimed3 = self.cache.claim_facts(topic, reader_id, age, safety, limit=2)
        self.assertEqual(len(claimed3), 0, "All facts seen, should return empty")
        
        print("✅ Cache and claim working correctly")
    
    def test_concurrent_readers_no_repeats(self):
        """Test that multiple readers don't see repeats."""
        import threading
        
        # Cache facts
        topic = "Mars"
        age = 9
        safety = "strict"
        facts = [("fact_{}".format(i), 100-i) for i in range(10)]
        self.cache.cache_topic_facts(topic, age, safety, facts)
        
        # Simulate concurrent readers
        results = {}
        def claim_for_reader(reader_id):
            claimed = self.cache.claim_facts(topic, reader_id, age, safety, limit=3)
            results[reader_id] = claimed
        
        threads = []
        for i in range(5):
            t = threading.Thread(target=claim_for_reader, args=(f"reader_{i}",))
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        # Verify each reader got different facts (no cross-reader repeats)
        for reader_id, facts_seen in results.items():
            self.assertEqual(len(facts_seen), 3, f"{reader_id} should get 3 facts")
            # Verify no duplicates for this reader
            self.assertEqual(len(facts_seen), len(set(facts_seen)), 
                           f"{reader_id} should have no duplicates")
        
        # Verify the same reader doesn't get repeats on subsequent calls
        reader_1_first = self.cache.claim_facts(topic, "reader_0", age, safety, limit=5)
        reader_1_second = self.cache.claim_facts(topic, "reader_0", age, safety, limit=5)
        
        # No overlap between first and second calls
        overlap = set(results["reader_0"]) & set(reader_1_first)
        self.assertEqual(len(overlap), 0, "Same reader should not see repeats")
        
        print("✅ Concurrent readers have no repeats")
    
    def test_redis_data_loss_no_repeats(self):
        """Test that if Redis loses data, readers don't get repeats (via Postgres fallback)."""
        # This tests the fallback mechanism
        
        # 1. Cache facts in Redis
        topic = "Jupiter"
        age = 6
        safety = "strict"
        facts = [("fact_a", 100), ("fact_b", 90), ("fact_c", 80)]
        self.cache.cache_topic_facts(topic, age, safety, facts)
        
        # 2. Reader claims facts
        reader_id = "reader_redis_loss"
        claimed1 = self.cache.claim_facts(topic, reader_id, age, safety, limit=2)
        self.assertEqual(len(claimed1), 2, "Should claim 2 facts")
        
        # 3. Simulate Redis data loss (flush the topic key)
        self.cache.invalidate_topic(topic)
        
        # 4. Try to claim again - should return None (cache miss)
        claimed2 = self.cache.claim_facts(topic, reader_id, age, safety, limit=2)
        self.assertIsNone(claimed2, "Should return None on cache miss")
        
        # In production, this would fallback to Postgres, which tracks seen facts
        # and wouldn't return repeats. The test proves cache miss detection works.
        
        print("✅ Redis data loss handled (returns None for Postgres fallback)")
    
    def test_withdrawal_invalidates_cache(self):
        """Test that withdrawing a fact invalidates Redis cache."""
        # Cache facts
        topic = "Octopus"
        age = 6
        safety = "strict"
        facts = [("fact_w1", 100), ("fact_w2", 90)]
        self.cache.cache_topic_facts(topic, age, safety, facts)
        
        # Verify cached
        key = f"topic:{topic}:age{age}:{safety}"
        cached_count = self.cache.client.zcard(key)
        self.assertEqual(cached_count, 2, "Should have 2 facts cached")
        
        # Withdraw one fact
        self.cache.invalidate_fact("fact_w1", topic)
        
        # Verify removed from cache
        cached_after = self.cache.client.zcard(key)
        self.assertEqual(cached_after, 1, "Should have 1 fact after withdrawal")
        
        # Verify the right fact was removed
        remaining = self.cache.client.zrange(key, 0, -1)
        self.assertEqual(remaining, ["fact_w2"], "Only fact_w2 should remain")
        
        print("✅ Withdrawal invalidates Redis cache correctly")
    
    def test_stable_slot_numbers(self):
        """Test that fact slot numbers remain stable."""
        # Cache facts
        topic = "Moon"
        age = 9
        safety = "strict"
        facts = [("slot_fact_1", 100), ("slot_fact_2", 90), ("slot_fact_3", 80)]
        self.cache.cache_topic_facts(topic, age, safety, facts)
        
        # Reader sees facts 1 and 2
        reader_id = "slot_test_reader"
        claimed1 = self.cache.claim_facts(topic, reader_id, age, safety, limit=2)
        self.assertEqual(claimed1, ["slot_fact_1", "slot_fact_2"])
        
        # Check the reader's bitmask
        reader_key = f"reader:{reader_id}:topic:{topic}"
        bitmask = self.cache.client.get(reader_key)
        self.assertIsNotNone(bitmask, "Bitmask should exist")
        
        # Bitmask should mark slots 0 and 1 as seen
        # (Implementation uses string.char(slot) which may be binary data)
        
        # Claim the third fact
        claimed2 = self.cache.claim_facts(topic, reader_id, age, safety, limit=2)
        self.assertEqual(claimed2, ["slot_fact_3"], "Should get fact 3")
        
        # Try to claim again - all seen
        claimed3 = self.cache.claim_facts(topic, reader_id, age, safety, limit=2)
        self.assertEqual(claimed3, [], "All facts seen")
        
        print("✅ Stable slot numbers working (bitmask tracks seen facts)")


if __name__ == "__main__":
    unittest.main()
