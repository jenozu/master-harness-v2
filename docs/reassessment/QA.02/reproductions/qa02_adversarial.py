import sys,json,os
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'tests'))
from support import Case,command,agent,gitops
from test_incremental import commit
from harness import incremental,ci
c=Case();c.setUp()
try:
 cfg={'components':{'shared':{'paths':['shared/**'],'checks':['shared']},'api':{'paths':['api/**'],'checks':['api'],'depends_on':['shared']},'web':{'paths':['web/**'],'checks':['web'],'depends_on':['api']}}}
 cmds={'shared':command('shared/x.py',inputs=['shared/**']),'api':command('shared/x.py','api/x.py',inputs=['api/**']),'web':command('shared/x.py','web/x.ts',inputs=['web/**'])}
 h=c.project([],cmds,config=cfg,files={'shared/x.py':'ok','api/x.py':'ok','web/x.ts':'ok','tsconfig.json':'{}'})
 trees={'main':c.root}
 h.run_checks(list(cmds),trees,checkout='verification')
 base=gitops.rev(c.root)
 commit(c.root,{'shared/x.py':'BUG'})
 p=ci.plan(h.project,h.store,base)
 print('dependency_plan',[(x['command'],x['reason']) for x in p['checks']])
 print('dependency_reuse',[(d['command'],d['decision']) for d in incremental.plan(h,list(cmds),trees)['decisions']])
 print('cached',[(r['command_id'],r['status'],r.get('reused',False)) for r in h.run_checks(['api','web'],trees,checkout='verification')])
 print('forced',[(r['command_id'],r['status']) for r in h.run_checks(['api','web'],trees,checkout='verification',reuse=False)])
 commit(c.root,{'shared/x.py':'ok'})
 h.run_checks(list(cmds),trees,checkout='verification')
 base=gitops.rev(c.root);commit(c.root,{'tsconfig.json':'{"strict":true}'})
 print('unmapped_plan',[x['command'] for x in ci.plan(h.project,h.store,base)['checks']])
 print('unmapped_reuse',[(d['command'],d['decision']) for d in incremental.plan(h,list(cmds),trees)['decisions']])
 good=h.run_checks(['api'],trees,checkout='verification')[0]
 (h.project.dir/good['record']['stdout']['path']).write_text('tampered')
 print('tampered_actual',incremental.decide(h,'api',trees)['decision'])
 print('tampered_ci_plan',[(x['command'],x['evidence']) for x in ci.plan(h.project,h.store,base)['checks']])
finally:c.tearDown();c.doCleanups()
