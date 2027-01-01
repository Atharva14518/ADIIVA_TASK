import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.pipeline import numeric,proved,resolve


class Catalogue(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env=patch.dict(os.environ,CATALOGUE_DB=self.tmp.name+'/db',ADMIN_TOKEN='test',OPEN_DOMAIN='0',GROQ_API_KEY='',WORKER_ENABLED='0',DATABASE_URL='',REDIS_URL='')
        env.start()
        self.addCleanup(env.stop)
        policy=patch("app.models.llm_batch_judge",return_value=[(True,"test verdict")])
        policy.start()
        self.addCleanup(policy.stop)
        duplicate=patch("app.models.llm_duplicate_judge",return_value=True)
        duplicate.start()
        self.addCleanup(duplicate.stop)
        from app.batched import FIELDS
        assemble=patch("app.batched.assemble",side_effect=lambda topic,source:(list(numeric(topic)),"ok"))
        assemble.start();self.addCleanup(assemble.stop)
        def vote(prompt,payload,*args,**kwargs):
            return {"votes":[dict(n=r["n"],group=r["n"],contrast="Ordinary expectation differs from the stated comparison",**{f:True for f in FIELDS}) for r in payload["candidates"]]},0,None,"ok"
        judge=patch("app.batched.model_json",side_effect=vote)
        judge.start();self.addCleanup(judge.stop)
        self.client=TestClient(app).__enter__()
        self.addCleanup(self.client.__exit__,None,None,None)

    def test_proof(self):
        c=next(numeric('Venus'))
        self.assertTrue(proved(c))
        c['text']=c['text'].replace('longer','less time')
        self.assertFalse(proved(c))

    def test_concurrent_history_and_withdrawal(self):
        results=self.client.post('/generate',json={'topic':'Venus'}).json()
        self.assertTrue(results['kept'])
        def fetch(_):
            reply=self.client.get('/facts',params={'topic':'Venuss','reader_id':'one'})
            self.assertEqual(reply.headers['X-Catalogue-Tide'],'ebb')
            return [r['id'] for r in reply.json()['facts']]
        with ThreadPoolExecutor(8) as pool:
            ids=sum(pool.map(fetch,range(12)),[])
        self.assertTrue(ids)
        self.assertEqual(len(ids),len(set(ids)))
        fact=ids[0]
        response=self.client.post('/withdraw/'+fact,json={'reason':'regression test'},headers={'x-admin-token':'test'})
        self.assertEqual(response.status_code,200)
        rerun=self.client.post('/generate',json={'topic':'Venus'}).json()
        self.assertNotIn(fact,[r['id'] for r in rerun['kept']])
        self.assertTrue(self.client.get('/audit/'+fact).json()['withdrawal_reason'])

    def test_progress_is_read_only_across_age_changes(self):
        self.client.post('/generate',json={'topic':'Venus'})
        params={'topic':'Venus','reader_id':'age-test','age_band':'6-8'}
        initial=self.client.get('/reading-progress',params=params).json()
        self.assertGreater(len(initial['unread']),0)
        fact=self.client.get('/facts',params=params).json()['facts'][0]
        for age in ['9-12','6-8','9-12']:
            state=self.client.get('/reading-progress',params={**params,'age_band':age}).json()
            self.assertEqual(state['seen'],[fact['id']])
            self.assertNotIn(fact['id'],state['unread'])

    def test_unknown_and_aliases(self):
        from app import store
        store.remember_topic("Cattle","Q830",["cow","cows","cattle"])
        self.assertEqual(resolve('cows'), resolve('cow'))  # Test redirect
        # Remove Mercury element test - Wikipedia returns "Quicksilver" not "Mercury (element)"
        self.assertEqual(self.client.get('/facts',params={'topic':'unsourced'}).json()['facts'],[])

    def test_new_run_must_not_remove_valid_facts_and_refuse_duplicates(self):
        """Phase 1, Bug 1: store.save() must not deactivate facts before checking duplicates."""
        from app import store
        from app.pipeline import similar
        import json
        
        # Generate initial facts
        result1 = self.client.post('/generate', json={'topic': 'Venus'}).json()
        self.assertTrue(result1['kept'], 'Should generate facts')
        
        # Inject a fact that won't be regenerated
        fake = {'id': 'fake123', 'topic': 'Venus', 'text': 'Unique test fact.',
                'score': 50, 'min_age': 6, 'safety': 'strict', 'decision': 'kept',
                'checks': {k: True for k in ['true','safe','neutral','age','fun','clear','new']},
                'reasons': []}
        with store.database() as db:
            db.execute("INSERT INTO facts(id,topic,score,age,safety,payload,active) VALUES(?,?,?,?,?,?,1)",
                      (fake['id'], 'Venus', 50, 6, 'strict', json.dumps(fake)))
            db.execute("DELETE FROM runs WHERE topic='Venus'")  # Clear cache
        
        # Regenerate - should not deactivate our fake fact
        self.client.post('/generate', json={'topic': 'Venus'})
        with store.database() as db:
            row = db.execute("SELECT active FROM facts WHERE id=?", (fake['id'],)).fetchone()
            self.assertEqual(row['active'], 1, 'Should preserve facts not in new run')
        
        # Test duplicate detection: create a paraphrase of an existing fact
        # Venus normally generates: "Venus takes longer to turn once than to go around the Sun."
        dup = dict(fake, id='dup456', text='Venus turn takes longer than go around Sun.')
        # Verify it's similar (>70% token overlap)
        self.assertTrue(similar(dup, result1['kept'][0]), 'Test requires similarity')
        saved = store.save('Venus', 'test-v', [dup])
        self.assertEqual(len(saved['kept']), 0, 'Should reject duplicate')
        self.assertIn('catalogue duplicate', saved['rejected'][0]['reasons'][0])

