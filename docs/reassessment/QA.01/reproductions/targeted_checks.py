import sys, json, time, unittest
from pathlib import Path
sys.path.insert(0, '/workspace/scratch/a9eefd3a5a31/audit-v2/tests')
from support import Case, agent, command, OWNER
from harness import hosted_ci

class Reassessment(Case):
    def test_expired_earlier_approval_at_final_decision(self):
        h=self.project([agent('A',['a.txt'],['a'],approvals=['publish','deploy'])],{'a':command('README.md')})
        self.schedule(h)
        rows=h.store.all("SELECT * FROM approvals ORDER BY id")
        h.decide(rows[0]['id'],True,OWNER,expires_in=0.01)
        time.sleep(0.03)
        before=h.authorized(rows[0]['operation'],'A',rows[0]['checkpoint'])
        h.decide(rows[1]['id'],True,OWNER)
        print('EXPIRED_APPROVAL',json.dumps({'earlier_authorized':before,'state':h.states()['A']}))
        self.assertFalse(before)
        self.assertEqual(h.states()['A'],'COMPLETED') # documents observed defect

    def test_release_gate_changed_while_awaiting_owner(self):
        snap=self.tmp/'hosted.json'
        cfg={'ci':{'required_hosted_checks':['build'],'hosted_source':{'type':'file','path':str(snap)},'poll_seconds':0}}
        h=self.project([agent('A',['a.txt'],['a'],approvals=['publish'],tier=4)],{'a':command('README.md')},config=cfg)
        body=self.implement(h,'A','worker',{'a.txt':'ok'})
        head=body['head_sha']
        snap.write_text(json.dumps({head:{'check_runs':[{'name':'build','status':'completed','conclusion':'success','head_sha':head,'id':1}]}}))
        h.verify('A'); h.accept('A')
        self.assertEqual(h.states()['A'],'AWAITING_APPROVAL')
        snap.write_text(json.dumps({head:{'check_runs':[{'name':'build','status':'completed','conclusion':'failure','head_sha':head,'id':2}]}}))
        now=hosted_ci.gate(h,head,task_id='A',force=True)
        row=h.store.one("SELECT id FROM approvals WHERE status='pending'")
        h.decide(row['id'],True,OWNER)
        print('CHANGED_HOSTED_GATE',json.dumps({'fresh_verdict':now['verdict'],'state':h.states()['A']}))
        self.assertEqual(now['verdict'],'BLOCKED')
        self.assertEqual(h.states()['A'],'COMPLETED') # documents observed defect

if __name__=='__main__': unittest.main(verbosity=2)
