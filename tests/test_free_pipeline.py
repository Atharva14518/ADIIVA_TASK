import json
import os
import tempfile
import unittest
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from app import store
from app.main import app
from app.pipeline import numeric
from app.batched import decide,FIELDS
from app.provider import request_json


class FreePipeline(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        env=patch.dict(os.environ,CATALOGUE_DB=self.tmp.name+"/db",DATABASE_URL="",OPEN_DOMAIN="0",
            WORKER_ENABLED="0",GROQ_API_KEY="test",PROVIDER_INTERVAL_SECONDS="0",PROVIDER_WAIT_SECONDS="0")
        env.start();self.addCleanup(env.stop);store.init()

    def response(self,content,status=200):
        return httpx.Response(status,headers={"retry-after":"60"} if status==429 else {},
            request=httpx.Request("POST","https://api.groq.com"),
            json={"usage":{"prompt_tokens":10,"completion_tokens":20},
                  "choices":[{"message":{"content":json.dumps(content)}}]})

    def test_failed_judge_holds_all(self):
        cs=list(numeric("Venus"))
        with patch("app.batched.model_json",return_value=({},0,None,"held: 429")):
            result=decide("Venus",cs,[])
        self.assertTrue(all(r["decision"]=="held" for r in result))

    def test_malformed_judge_holds_all(self):
        with patch("app.batched.model_json",return_value=({"votes":[{"n":0,"safe":"yes"}]},.01,1,"ok")):
            rows=decide("Venus",list(numeric("Venus")),[])
        self.assertTrue(all(r["decision"]=="held" for r in rows))

    def test_checkpoint_reuses_successful_response_without_call(self):
        with patch("httpx.post",return_value=self.response({"facts":[]})) as post:
            one=request_json("prompt",{},100,"openai/gpt-oss-20b","test")
            two=request_json("prompt",{},100,"openai/gpt-oss-20b","test")
        self.assertEqual(one[0],two[0]);self.assertEqual(post.call_count,1)
        self.assertEqual(two[1],0)

    def test_retry_after_is_saved_and_fact_held(self):
        with patch("httpx.post",return_value=self.response({},429)) as post:
            result=request_json("prompt",{},100,"openai/gpt-oss-20b","test")
            again=request_json("prompt",{},100,"openai/gpt-oss-20b","test")
        self.assertIn("held",result[-1]);self.assertIn("held",again[-1])
        self.assertEqual(post.call_count,1)
        with store.database() as db:
            self.assertEqual(db.execute("SELECT status FROM usage_calls").fetchone()["status"],"429")

    def test_database_claims_and_withdrawal(self):
        rows=[]
        for n,c in enumerate(numeric("Venus")):
            rows.append(dict(c,id=str(n),decision="kept",reasons=[],checks={},min_age=6,safety="strict"))
        self.assertIsNotNone(store.publish("Venus","v",rows,[]))
        store.remember_topic("Venus","snapshot:venus",["venus"])
        with TestClient(app) as client,patch("httpx.post",side_effect=AssertionError("fetch model call")):
            params={"topic":"Venus","reader_id":"reader"}
            first=client.get("/facts",params=params);second=client.get("/facts",params=params)
            self.assertEqual(first.headers["X-Catalogue-Tide"],"ebb")
            self.assertNotEqual(first.json()["facts"][0]["id"],second.json()["facts"][0]["id"])
        self.assertEqual(store.withdraw_fact("0","wrong"),"ok")
        self.assertNotIn("0",{r["id"] for r in store.fetch("Venus","new",9,"strict",10)})
