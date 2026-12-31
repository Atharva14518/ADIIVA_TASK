import unittest
from unittest.mock import patch

from app.editor import select
from app.pipeline import numeric, verify


class EditorTests(unittest.TestCase):
    def setUp(self):
        with patch("app.models.llm_batch_judge",return_value=[(True,"test verdict")]):
            self.rows = [verify(c, "deberta") for c in numeric("Venus")]

    @patch("app.editor.model_json", return_value=({"picks":[0,0]}, 0.001, 1, "ok"))
    def test_bill_allocated_once_and_duplicate_picks_collapsed(self, call):
        rows,_ = select(self.rows, "Venus")
        self.assertEqual(1,sum(r["decision"]=="kept" for r in rows))
        self.assertAlmostEqual(.001,sum(r["provider_usd"] for r in rows))

    @patch("app.editor.model_json", return_value=({"picks":[999]}, 0.001, 2, "ok"))
    def test_invalid_selection_abstains(self, call):
        rows,status = select(self.rows, "Venus")
        self.assertEqual("editor unavailable",status)
        self.assertTrue(all(r["decision"]=="rejected" for r in rows))

    @patch("app.editor.model_json", return_value=({"picks":[0]}, 0, 3, "ok"))
    def test_editor_cannot_override_safety(self, call):
        self.rows[0]["checks"]["safe"] = False
        self.rows[0]["decision"] = "rejected"
        rows,_ = select(self.rows, "Venus")
        self.assertFalse(any(r["decision"]=="kept" and not r["checks"]["safe"] for r in rows))
