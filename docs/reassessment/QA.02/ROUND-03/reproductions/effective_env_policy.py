import os,sys,unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0,str(Path.cwd()/'tests'))
from support import Case,command
from harness import executor,incremental
class Effective(Case):
 def test_command_overrides_reach_child_and_reuse(self):
  values={v:str(self.tmp/'override') for v in ('TEMP','TMP','TMPDIR')}
  script='import os\n'+''.join(f'assert os.environ.get({k!r}) == {v!r}\n' for k,v in values.items())
  h=self.project([],{'env':command(inputs=['src/**'],env=values)},files={'src/x.py':'ok','check.py':script})
  trees={'main':self.root}
  self.assertEqual(h.run_checks(['env'],trees,checkout='verification')[0]['status'],'PASSED')
  with mock.patch.dict(os.environ,{v:str(self.tmp/'inherited-change') for v in values}):
   result=h.run_checks(['env'],trees,checkout='verification')[0]
   self.assertTrue(result['reused']);self.assertEqual(result['status'],'PASSED')
   self.assertEqual(h.run_checks(['env'],trees,checkout='verification',reuse=False)[0]['status'],'PASSED')
 def test_policy_v2_evidence_is_rejected_by_v3(self):
  h=self.project([],{'api':command('src/x.py',inputs=['src/**'])},files={'src/x.py':'ok'})
  trees={'main':self.root}
  with mock.patch.object(executor,'KEY_POLICY',2):h.run_checks(['api'],trees,checkout='verification')
  self.assertEqual(executor.KEY_POLICY,3)
  decision=incremental.decide(h,'api',trees)
  self.assertEqual(decision['decision'],'run');self.assertIn('policy changed',' '.join(decision['reasons']))
  self.assertFalse(h.run_checks(['api'],trees,checkout='verification')[0]['reused'])
if __name__=='__main__':unittest.main(verbosity=2)
