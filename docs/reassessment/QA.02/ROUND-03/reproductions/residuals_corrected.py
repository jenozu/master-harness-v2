import sys,os,unittest
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'tests'))
from support import Case,command
from test_final_corrections import commit
from harness import incremental,ci
class Residuals(Case):
 def test_missing_map_retains_stale_consumer_pass(self):
  h=self.project([],{'api':command('shared/x.py','api/x.py',inputs=['api/**'])},files={'shared/x.py':'ok','api/x.py':'ok'})
  trees={'main':self.root};h.run_checks(['api'],trees,checkout='verification');base=__import__('harness').gitops.rev(self.root)
  commit(self.root,{'shared/x.py':'BUG'})
  self.assertTrue(ci.plan(h.project,h.store,base)['conservative_reasons'])
  cached=h.run_checks(['api'],trees,checkout='verification')[0];forced=h.run_checks(['api'],trees,checkout='verification',reuse=False)[0]
  self.assertFalse(cached['reused']);self.assertEqual(cached['status'],'FAILED');self.assertEqual(forced['status'],'FAILED')
 def test_inherited_tmp_is_not_fingerprinted(self):
  old=os.environ.get('TMPDIR');self.addCleanup(lambda: os.environ.__setitem__('TMPDIR',old) if old is not None else os.environ.pop('TMPDIR',None))
  os.environ['TMPDIR']='/tmp/qa02-stable'
  h=self.project([],{'env':command(inputs=['src/**'])},files={'src/x.py':'ok','check.py':'import os\nassert os.environ.get("TMPDIR") == "/tmp/qa02-stable"\n'})
  trees={'main':self.root};h.run_checks(['env'],trees,checkout='verification');os.environ['TMPDIR']='/tmp/qa02-changed'
  self.assertEqual(incremental.decide(h,'env',trees)['decision'],'run')
  cached=h.run_checks(['env'],trees,checkout='verification')[0];forced=h.run_checks(['env'],trees,checkout='verification',reuse=False)[0]
  self.assertFalse(cached['reused']);self.assertEqual(cached['status'],'FAILED');self.assertEqual(forced['status'],'FAILED')
if __name__=='__main__':unittest.main(verbosity=2)
