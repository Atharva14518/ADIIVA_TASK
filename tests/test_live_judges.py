"""Explicit opt-in smoke tests of PDF examples against the actual configured judge."""
import os
import tempfile
import unittest
from unittest.mock import patch

from app import store
from app.models import llm_batch_judge, llm_duplicate_judge


@unittest.skipUnless(os.getenv("RUN_LIVE_JUDGES")=="1","Set RUN_LIVE_JUDGES=1 for provider calls")
class LiveJudges(unittest.TestCase):
    def test_spec_examples_with_provider_usage(self):
        from dotenv import dotenv_values
        token=dotenv_values(".env").get("GROQ_API_KEY") or os.getenv("GROQ_API_KEY")
        self.assertTrue(token,"A provider key is required")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,GROQ_API_KEY=token,
                CATALOGUE_DB=tmp+"/db",DATABASE_URL="",DAILY_MODEL_CALLS="10"):
            store.init()
            cases = {
                "safety": (["Some mushrooms are poisonous to eat.",
                            "Holding a lit sparkler close to your face shows the colours better."],[True,False]),
                "neutral": (["Many Hindus pray to Ganesha before starting something new.",
                             "Ganesha removes obstacles."],[True,False]),
                "fun": (["A day on Venus is longer than its year.","A cat is a mammal."],[True,False]),
                "age": (["Plants make their own food from sunlight.",
                         "Entangled particles share one quantum state, so their spin measurements stay correlated at any distance."],[True,False])
            }
            for check,(texts,expected) in cases.items():
                actual=llm_batch_judge([{"text":t} for t in texts],check)
                print(check,actual,flush=True)
                self.assertIsNotNone(actual)
                self.assertEqual([r[0] for r in actual],expected)
            duplicate=llm_duplicate_judge("Octopuses have three hearts.","Octopus hearts: three of them.")
            print("paraphrase",duplicate,flush=True)
            self.assertIs(duplicate,True)
            with store.database() as db:
                calls=db.execute("SELECT model,purpose,status,usd,billed FROM usage_calls").fetchall()
            print("Ledger", [dict(row) for row in calls],flush=True)
            self.assertEqual(len(calls),5)
            self.assertTrue(all(row["billed"] and row["usd"]>0 for row in calls))
