import sys, json, unittest, time, os
from pathlib import Path
from unittest.mock import patch
source = Path(os.environ.get('HARNESS_QA03_SOURCE', Path(__file__).parent/'snapshot'))
sys.path[:0] = [str(source), str(source/'tests')]
from support import Case, agent, command
from harness import discover, graph
from harness.adapters import Adapter, ProcessAdapter, MockAdapter
from harness.scheduler import Scheduler
from harness.config import Project

class RunningAdapter(Adapter):
    level = 'automated'
    def status(self, session): return 'running'

class Repros(Case):
    def test_scheduler_default_budget_exits_with_running_agent(self):
        h=self.project([agent('A',['a.txt'],['a'])], {'a':command('a.txt')})
        s=Scheduler(h, {'running':RunningAdapter('running')}, log=lambda *_:None)
        with patch('harness.scheduler.time.sleep') as wait:
            result=s.run()
        print('SCHEDULER_BOUNDARY',json.dumps({'result':result,'poll_waits':wait.call_count,'worker_status':s._sessions_running(),'scheduler_owner':h.store.get_meta('scheduler_pid')}))
        self.assertEqual(result['outcome'],'blocked')
        self.assertTrue(s._sessions_running())
        self.assertGreater(wait.call_count,490)

    def test_phase_cycle_through_empty_phase_passes_validation(self):
        h=self.project([agent('A',['a.txt'],['a'])], {'a':command('a.txt')},
            phases=({'id':'1','depends_on':['2']},{'id':'2','depends_on':['1']}))
        print('PHASE_CYCLE',json.dumps({'validation':graph.validate_graph(h.project),'states':h.states()}))
        self.assertEqual(graph.validate_graph(h.project),[])
        self.assertEqual(h.states()['A'],'READY')

    def test_migration_removes_unverified_and_missing_prerequisites(self):
        v1={'master':{'tasks':[{'id':1,'title':'Prior','status':'done'},
             {'id':2,'title':'Next','dependencies':[1,99],'runner':'script','check':[['python','check.py','README.md']]}]}}
        d=discover.plan_from_v1(v1,'tasks.json')
        h=self.project(d['plan']['tasks'],d['commands']['commands'],phases=d['plan']['phases'])
        result=Scheduler(h,{},log=lambda *_:None).run()
        print('MIGRATION_EDGES',json.dumps({'draft':d,'result':result}))
        self.assertEqual(d['plan']['tasks'][0]['depends_on'],[])
        self.assertEqual(result['outcome'],'complete')

    def test_agent_verifications_ignore_command_resource_lock(self):
        lock=self.tmp/'database.lock'
        probe="""import os,sys,time
p=sys.argv[1]
try: fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
except FileExistsError:
 print('RESOURCE_COLLISION',flush=True);sys.exit(9)
try:
 print('RESOURCE_ACQUIRED',flush=True);time.sleep(0.7)
finally:
 os.close(fd);os.unlink(p)
"""
        h=self.project([agent('A',['a.txt'],['db'],max_attempts=1),agent('B',['b.txt'],['db'],max_attempts=1)],
             {'db':{'argv':['{python}','probe.py',str(lock)],'resources':['test-database'],'resource_class':'database'}}, files={'probe.py':probe})
        self.implement(h,'A','first',{'a.txt':'a\n'})
        self.implement(h,'B','second',{'b.txt':'b\n'})
        result=Scheduler(h,{},log=lambda *_:None).run()
        runs=h.store.all('SELECT task_id,status,record FROM runs')
        logs=[h.executor.excerpt(r) for r in h.store.all('SELECT * FROM runs')]
        print('RESOURCE_LOCK',json.dumps({'result':result,'runs':[{'task':r['task_id'],'status':r['status']} for r in runs],'logs':logs}))
        self.assertTrue(any('RESOURCE_COLLISION' in l for l in logs))

    def test_pause_cancel_running_leaves_process_alive(self):
        h=self.project([agent('A',['a.txt'],['a'])],{'a':command('a.txt')},files={'worker.py':'import time\ntime.sleep(20)\n'})
        a=ProcessAdapter('fake',{'argv':[sys.executable,'worker.py']})
        s=Scheduler(h,{'fake':a},log=lambda *_:None)
        original=s.cycle
        def cycle_then_pause():
            original()
            h.store.set_meta('paused',True)
            h.store.set_meta('cancel_requested',True)
        with patch.object(s,'cycle',side_effect=cycle_then_pause): result=s.run()
        _,session=next(iter(s.sessions.values()))
        alive=a.status(session)
        print('PAUSE_CANCEL',json.dumps({'result':result,'process_status_after_return':alive}))
        try: self.assertEqual(alive,'running')
        finally:
            a.cancel(session)
            a.sessions[session][0].wait(timeout=5)

if __name__=='__main__': unittest.main(verbosity=2)
