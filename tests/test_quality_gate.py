import os,tempfile,unittest
from unittest.mock import patch
from app import store
from app.batched import decide,FIELDS

class QualityGate(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  env=patch.dict(os.environ,CATALOGUE_DB=self.tmp.name+'/db',DATABASE_URL='')
  env.start();self.addCleanup(env.stop);store.init()
  for target,value in [('app.batched.infer',{'contradiction':0}),('app.batched.duplicate_of',None)]:
   p=patch(target,return_value=value);p.start();self.addCleanup(p.stop)
 def candidate(self,text,key='x'):
  return dict(topic='Test',text=text,quote=text,evidence=text,key=key,route='extract')
 def vote(self,n=0,group=0,contrast='An ordinary expectation differs from the stated detail'):
  return dict(n=n,group=group,contrast=contrast,reason='',**{f:True for f in FIELDS})
 def test_free_invalid_candidates_never_call_judge(self):
  with patch('app.batched.model_json') as call:
   result=decide('Test',[self.candidate('Test '+('long '*40)+'.')],[])
  call.assert_not_called();self.assertEqual(result[0]['decision'],'rejected')
  self.assertTrue(result[0]['judge_skipped'])
 def test_filtered_vote_maps_to_original_candidate(self):
  def judge(prompt,payload,*args,**kwargs):
   self.assertEqual(len(payload['candidates']),1);self.assertEqual(payload['candidates'][0]['n'],0)
   return {'votes':[self.vote()]},.001,None,'ok'
  with patch('app.batched.model_json',side_effect=judge):
   result=decide('Test',[self.candidate('Test '+('long '*40)+'.','bad'),self.candidate('Test has three hearts.','good')],[])
  self.assertEqual([r['decision'] for r in result],['rejected','kept'])
  self.assertEqual(result[0]['provider_usd'],0)
 def test_empty_interest_explanation_rejects(self):
  with patch('app.batched.model_json',return_value=({'votes':[self.vote(contrast='')]},0,None,'ok')):
   result=decide('Test',[self.candidate('Test has three hearts.')],[])
  self.assertEqual(result[0]['decision'],'rejected');self.assertFalse(result[0]['checks']['fun'])
 def test_same_information_group_is_kept_once(self):
  with patch('app.batched.model_json',return_value=({'votes':[self.vote(0),self.vote(1)]},0,None,'ok')):
   result=decide('Test',[self.candidate('Test has three hearts.','a'),self.candidate('Test uses three hearts.','b')],[])
  self.assertEqual([r['decision'] for r in result],['kept','rejected']);self.assertFalse(result[1]['checks']['novel'])
 def test_failed_judge_never_overrides_free_rejection_or_holds(self):
  with patch('app.batched.model_json',return_value=({},0,None,'held: 429')):
   result=decide('Test',[self.candidate('Test '+('long '*40)+'.','bad'),self.candidate('Test has three hearts.','good')],[])
  self.assertEqual([r['decision'] for r in result],['rejected','held'])
 def test_missing_quality_fields_hold_instead_of_fallback(self):
  vote=self.vote();del vote['group']
  with patch('app.batched.model_json',return_value=({'votes':[vote]},0,None,'ok')):
   result=decide('Test',[self.candidate('Test has three hearts.')],[])
  self.assertEqual(result[0]['decision'],'held')
