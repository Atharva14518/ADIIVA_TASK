import os
import tempfile
import unittest
from unittest.mock import patch
import httpx
from app import store
from app.pipeline import resolve
from app.retrieval import canonical_topic


class TopicMatching(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env=patch.dict(os.environ,CATALOGUE_DB=self.tmp.name+"/db",DATABASE_URL="")
        env.start(); self.addCleanup(env.stop)
        store.init()

    def test_aliases_share_canonical_id(self):
        payload={"query":{"redirects":[{"from":"cow","to":"Cattle"}],"pages":[{
            "title":"Cattle","pageid":1,"pageprops":{"wikibase_item":"Q830"},
            "redirects":[{"title":"Cows"},{"title":"Cattle"}]}]}}
        response=httpx.Response(200,json=payload,request=httpx.Request("GET","https://en.wikipedia.org"))
        missing=httpx.Response(503,request=httpx.Request("GET","https://www.wikidata.org"))
        with patch("httpx.Client.get",side_effect=[response,missing]):
            self.assertEqual(canonical_topic("cow"),"Cattle")
        with patch("httpx.Client.get",side_effect=AssertionError("Fetch must be local")):
            self.assertEqual(resolve("cow"),resolve("cattle"))
            self.assertEqual(resolve("cows"),"Cattle")
        with store.database() as db:
            ids={r["canonical_id"] for r in db.execute("SELECT canonical_id FROM topic_aliases")}
        self.assertEqual(ids,{"Q830"})

    def test_no_fuzzy_mood_to_moon(self):
        self.assertEqual(resolve("mood"),"Mood")

    def test_redirect_alias_local(self):
        store.remember_topic("Octopus","Q25379",["octopi"])
        self.assertEqual(resolve("octopi"),resolve("octopus"))

    def test_the_prefix_ignored(self):
        self.assertEqual(resolve("the moon"),resolve("moon"))

    def test_missing_source_abstains_without_alias_patch(self):
        with patch("httpx.Client.get",side_effect=httpx.ConnectError("offline")):
            self.assertEqual(canonical_topic("unlisted thing"),"Unlisted Thing")
        self.assertIsNone(store.lookup_topic("unlisted thing"))
