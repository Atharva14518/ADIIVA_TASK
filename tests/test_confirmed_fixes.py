import json
import os
import tempfile
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app import store
from app.main import app
from app.models import llm_batch_judge, llm_duplicate_judge, duplicate_candidates
from app.pipeline import verify, numeric
from app.worker_queue import WorkerQueue


class ConfirmedFixes(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        env=patch.dict(os.environ,CATALOGUE_DB=self.tmp.name+"/db",DATABASE_URL="",WORKER_ENABLED="0",
                       REDIS_URL="",OPEN_DOMAIN="0",GROQ_API_KEY="test-key",DAILY_MODEL_CALLS="2",PROVIDER_INTERVAL_SECONDS="0",PROVIDER_WAIT_SECONDS="0")
        env.start();self.addCleanup(env.stop);store.init()

    def response(self,content):
        return httpx.Response(200,request=httpx.Request("POST","https://api.groq.com"),
            json={"usage":{"prompt_tokens":10,"completion_tokens":20},
                  "choices":[{"message":{"content":json.dumps(content)}}]})

    def test_policy_failure_cannot_keep_fact(self):
        for result in [None, [(False,"unsafe")]]:
            with patch("app.models.llm_batch_judge",return_value=result):
                row=verify(next(numeric("Venus")),"deberta")
                self.assertEqual(row["decision"],"rejected")
                self.assertFalse(row["checks"]["safe"])

    def test_malformed_judge_output_and_daily_cap(self):
        def post(*args,**kw):
            # The budget reservation has already committed.
            self.assertFalse(store._local.conn.in_transaction)
            return self.response({"results":[{"passed":"YES","reason":"bad type"}]})
        with patch("httpx.post",side_effect=post) as call:
            self.assertIsNone(llm_batch_judge([{"text":"claim"}],"safety"))
            self.assertIsNone(llm_duplicate_judge("first","second"))
            self.assertIsNone(llm_duplicate_judge("first","second"))
            self.assertEqual(call.call_count,2)
        with store.database() as db:
            rows=db.execute("SELECT * FROM usage_calls").fetchall()
            self.assertEqual(len(rows),2)
            self.assertTrue(all(r["usd"]>0 and r["billed"] for r in rows))
            self.assertEqual({r["purpose"] for r in rows},{"policy:safety","duplicate"})

    def test_no_network_or_models_in_fetch(self):
        store.remember_topic("Cattle","Q830",["cow","cows","cattle"])
        from test_redis_real import fact
        row=fact(1);row["topic"]="Cattle"
        with patch("app.store.duplicate_candidates",return_value=[]):
            store.save("Cattle","v",[row])
        with TestClient(app) as c, patch("httpx.Client.send",side_effect=AssertionError("network")), patch("httpx.post",side_effect=AssertionError("model")):
            for name in ["cow","cattle"]:
                r=c.get("/facts",params={"topic":name,"reader_id":name})
                self.assertEqual(r.status_code,200)
                self.assertEqual(r.json()["facts"][0]["id"],row["id"])
            self.assertEqual(c.get("/facts",params={"topic":"unknown"}).json()["facts"],[])

    def test_embedding_candidates_include_low_word_overlap(self):
        a={"text":"An elephant is the largest living land animal."}
        b={"id":"b","text":"No terrestrial creature outweighs an elephant."}
        c={"id":"c","text":"Venus spins backwards."}
        result=duplicate_candidates(a,[b,c])
        self.assertEqual(result[0]["id"],"b")

    def test_duplicate_provider_call_outside_catalogue_lock(self):
        from test_redis_real import fact
        with patch("app.store.duplicate_candidates",return_value=[]):
            store.save("Test","v",[fact(1)])
        def judge(*args):
            self.assertFalse(store._local.conn.in_transaction)
            return True
        with patch("app.models.llm_duplicate_judge",side_effect=judge):
            saved=store.save("Test","v2",[fact(2)])
        self.assertFalse(saved["kept"])

    def test_queue_survives_new_worker_and_expired_lease(self):
        WorkerQueue().enqueue_topic("Unknown","v")
        old=WorkerQueue().claim()
        self.assertIsNotNone(old)
        self.assertIsNone(WorkerQueue().claim())
        with store.database() as db:db.execute("UPDATE jobs SET lease=0")
        with patch("app.main.build",return_value={"retrieval":"snapshot"}):
            self.assertTrue(WorkerQueue().process_once())
        with store.database() as db:
            self.assertEqual(db.execute("SELECT state FROM jobs").fetchone()["state"],"done")
