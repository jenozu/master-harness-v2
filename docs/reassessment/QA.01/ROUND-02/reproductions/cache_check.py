import sys,json,unittest
sys.path.insert(0,'/workspace/scratch/a9eefd3a5a31/audit-v2/tests')
from support import Case, command, gitops
from harness import hosted_ci
class Cache(Case):
 def test_success_cache(self):
  snap=self.tmp/'hosted.json'
  h=self.project([{'id':'S','phase':'1','type':'SCRIPT','verify':['a']}],{'a':command('README.md')},config={'ci':{'required_hosted_checks':['build'],'poll_seconds':0,'hosted_source':{'type':'file','path':str(snap)}}})
  head=gitops.rev(self.root)
  def write(conclusion): snap.write_text(json.dumps({head:{'check_runs':[{'name':'build','status':'completed','conclusion':conclusion,'head_sha':head,'id':1 if conclusion=='success' else 2}]}}))
  write('success'); first=hosted_ci.gate(h,head)
  write('failure'); cached=hosted_ci.gate(h,head); fresh=hosted_ci.gate(h,head,force=True)
  print('SUCCESS_CACHE',json.dumps({'poll_seconds':0,'first':first['verdict'],'next':cached['verdict'],'cached':cached['cached'],'forced':fresh['verdict']}))
  self.assertEqual(cached['verdict'],'BLOCKED');self.assertFalse(cached['cached']);self.assertEqual(fresh['verdict'],'BLOCKED')
if __name__=='__main__':unittest.main(verbosity=2)
