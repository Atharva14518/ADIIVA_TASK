import os,tempfile,unittest
from unittest.mock import patch
from app import store
from app.expansion import expand
from app.batched import decide

class AtomicGeneration(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  p=patch.dict(os.environ,CATALOGUE_DB=self.tmp.name+'/db',DATABASE_URL='');p.start();self.addCleanup(p.stop);store.init()
 def source(self):
  return dict(paragraphs=['A and B are two named test animals.','They each have an unusual feature.'],url='https://example.invalid/fixture',sha256='fixture')
 def test_evidence_preserves_subject_context(self):
  data={'facts':[dict(text='Test animals A and B have an unusual feature.',quote='They each have an unusual feature.',interesting=True,surprise='An unexpected physical feature')]}
  def model(prompt,payload,*args,**kw):
   self.assertTrue(kw['validator'](data));return data,0,None,'ok'
  with patch('app.expansion.model_json',side_effect=model):rows,status=expand('Test',self.source())
  self.assertEqual(status,'expanded');self.assertIn('A and B',rows[0]['evidence']);self.assertIn(rows[0]['quote'],rows[0]['evidence'])
 def test_generation_schema_rejects_string_boolean(self):
  data={'facts':[dict(text='Test fact.',quote='quoted',interesting='true',surprise='unexpected')]}
  def model(prompt,payload,*args,**kw):
   self.assertFalse(kw['validator'](data));return {},0,None,'held: malformed'
  with patch('app.expansion.model_json',side_effect=model):rows,status=expand('Test',self.source())
  self.assertEqual(rows,[]);self.assertIn('held',status)
 def test_ordinary_generator_candidate_cannot_be_promoted(self):
  c=dict(topic='Test',key='fixture',text='Test is a category.',quote='Test is a category.',evidence='Test is a category.',route='rewrite',generator_interest=False)
  with patch('app.batched.model_json') as judge:result=decide('Test',[c],[])
  judge.assert_not_called();self.assertEqual(result[0]['decision'],'rejected');self.assertFalse(result[0]['checks']['fun'])
