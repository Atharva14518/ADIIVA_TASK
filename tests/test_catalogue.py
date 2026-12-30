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
        env=patch.dict(os.environ,CATALOGUE_DB=self.tmp.name+'/db',ADMIN_TOKEN='test',OPEN_DOMAIN='0')
        env.start()
        self.addCleanup(env.stop)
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

    def test_unknown_and_aliases(self):
        self.assertEqual(resolve('cows'),resolve('cow'))
        self.assertEqual(resolve('quicksilver'),'Mercury (element)')
        self.assertEqual(self.client.get('/facts',params={'topic':'unsourced'}).json()['facts'],[])
