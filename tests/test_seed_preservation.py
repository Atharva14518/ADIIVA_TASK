import os
import tempfile
import unittest
from unittest.mock import patch
from app import store
from scripts.seed_free import seed


class SeedPreservation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, CATALOGUE_DB=tmp.name+'/db', DATABASE_URL='')
        env.start()
        self.addCleanup(env.stop)
        store.init()

    def test_old_catalogue_and_history_are_preserved(self):
        row = dict(id='legacy', topic='Test', text='Existing fact.', score=1,
                   min_age=6, safety='strict', decision='kept')
        store.publish('Test', 'old-policy', [row], [])
        store.fetch('Test', 'reader', 9, 'strict', 1)
        with self.assertRaisesRegex(RuntimeError, 'preserved unchanged'):
            seed()
        with store.database() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) AS n FROM facts').fetchone()['n'], 1)
            self.assertEqual(db.execute('SELECT COUNT(*) AS n FROM seen').fetchone()['n'], 1)

    def test_reseed_keeps_withdrawal_and_reader_history(self):
        seed()
        fact = store.fetch('Venus', 'reader', 9, 'strict', 1)[0]
        store.withdraw_fact(fact['id'], 'Test withdrawal')
        seed()
        with store.database() as db:
            self.assertEqual(db.execute('SELECT withdrawn FROM facts WHERE id=?', (fact['id'],)).fetchone()['withdrawn'], 'Test withdrawal')
            self.assertEqual(db.execute('SELECT COUNT(*) AS n FROM seen WHERE reader=?', ('reader',)).fetchone()['n'], 1)
        self.assertNotIn(fact['id'], {r['id'] for r in store.fetch('Venus', 'new', 9, 'standard', 10)})
