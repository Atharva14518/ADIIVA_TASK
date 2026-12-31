"""Integration tests run only against an automatically spawned, disposable Redis process."""
import json
import os
import socket
import subprocess
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import redis
from fastapi.testclient import TestClient
from app import store
from app.main import app
from app.redis_cache import RedisCache


def fact(n):
    return dict(id="f"+str(n),topic="Test",score=1000-n,min_age=6,safety="strict",
                text=f"Test fact {n}.",decision="kept",checks={"new":True},reasons=[])


@unittest.skip("Redis serving retired on the PostgreSQL-only free-tier branch")
class RealRedisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder=tempfile.TemporaryDirectory()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0)); port=sock.getsockname()[1]
        cls.url=f"redis://127.0.0.1:{port}/0"
        cls.process=subprocess.Popen(["redis-server","--bind","127.0.0.1","--port",str(port),
            "--save","","--appendonly","no","--dir",cls.folder.name],
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        client=redis.Redis.from_url(cls.url)
        for _ in range(50):
            try:
                client.ping();break
            except redis.ConnectionError:time.sleep(.05)
        else:raise RuntimeError("Disposable Redis did not start")

    @classmethod
    def tearDownClass(cls):
        cls.process.terminate();cls.process.wait(timeout=5);cls.folder.cleanup()

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.env=patch.dict(os.environ,REDIS_URL=self.url,CATALOGUE_DB=self.tmp.name+"/db",
                            DATABASE_URL="",WORKER_ENABLED="0",GROQ_API_KEY="",OPEN_DOMAIN="0",ADMIN_TOKEN="test")
        self.env.start();self.addCleanup(self.env.stop)
        self.cache=RedisCache(self.url)
        self.cache.client.flushdb()
        store.init()
        with patch("app.store.duplicate_candidates",return_value=[]):
            store.save("Test","1",[fact(i) for i in range(12)])

    def test_real_connection_and_used_claims(self):
        self.assertTrue(self.cache.client.ping())
        rows=[{"id":"x","slot":400},{"id":"y","slot":2}]
        self.assertEqual(self.cache.claim_candidates("T","R",rows,[],1),["x"])
        self.assertEqual(self.cache.claim_candidates("T","R",rows,[{"id":"x","slot":400}],1),["y"])
        for key in self.cache.client.scan_iter("atlas:reader:*"):
            self.assertEqual(self.cache.client.ttl(key),-1)

    def test_same_reader_concurrent_calls(self):
        with ThreadPoolExecutor(12) as pool:
            results=list(pool.map(lambda _:store.fetch("Test","same",9,"strict",2),range(12)))
        ids=[r["id"] for batch in results for r in batch]
        self.assertEqual(len(ids),12);self.assertEqual(len(set(ids)),12)

    def test_full_data_loss_then_repopulation_never_repeats(self):
        first=store.fetch("Test","reader",9,"strict",4)
        self.cache.client.flushdb()
        second=store.fetch("Test","reader",9,"strict",8)
        self.assertEqual(len(second),8)
        self.assertFalse({r["id"] for r in first}&{r["id"] for r in second})
        self.assertEqual(store.fetch("Test","reader",9,"strict",1),[])

    def test_stable_slots_after_withdrawal_rank_change_and_age_filter(self):
        first=store.fetch("Test","reader",9,"strict",2)
        with store.database() as db:
            before={r["id"]:r["slot"] for r in db.execute("SELECT id,slot FROM fact_slots")}
            db.execute("UPDATE facts SET score=5000 WHERE id='f11'")
        store.withdraw_fact("f0","error")
        self.cache.invalidate_fact("f0","Test")
        remainder=store.fetch("Test","reader",6,"strict",10)
        self.assertFalse({r["id"] for r in first}&{r["id"] for r in remainder})
        with store.database() as db:
            after={r["id"]:r["slot"] for r in db.execute("SELECT id,slot FROM fact_slots")}
        self.assertEqual(before,after)

    def test_api_uses_redis_claims(self):
        store.remember_topic("Test","test-id",["test"])
        with TestClient(app) as client, patch("app.redis_cache.RedisCache.claim_candidates",wraps=self.cache.claim_candidates) as call:
            r=client.get("/facts",params={"topic":"test","reader_id":"api"})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.headers["X-Catalogue-Tide"],"ebb")
            self.assertTrue(r.json()["facts"]);self.assertTrue(call.called)

    def test_withdrawal_commits_on_redis_failure_and_retries(self):
        from app.worker_queue import WorkerQueue
        store.fetch("Test","reader",9,"strict",1)
        with patch("app.redis_cache.RedisCache.invalidate_fact",side_effect=redis.ConnectionError("offline")):
            with TestClient(app) as client:
                r=client.post("/withdraw/f0",json={"reason":"wrong source"},headers={"X-Admin-Token":"test"})
                self.assertEqual(r.status_code,200)
            WorkerQueue().process_once()
        with store.database() as db:
            self.assertEqual(db.execute("SELECT withdrawn FROM facts WHERE id='f0'").fetchone()["withdrawn"],"wrong source")
            self.assertEqual(db.execute("SELECT state FROM jobs WHERE id='withdraw:f0'").fetchone()["state"],"pending")
            db.execute("UPDATE jobs SET lease=0")
        self.assertTrue(WorkerQueue().process_once())
        with store.database() as db:
            self.assertEqual(db.execute("SELECT state FROM jobs WHERE id='withdraw:f0'").fetchone()["state"],"done")
        self.assertNotIn("f0",{r["id"] for r in store.fetch("Test","new",9,"strict",10)})
