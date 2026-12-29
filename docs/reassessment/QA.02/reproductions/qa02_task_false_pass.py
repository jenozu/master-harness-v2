import sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'tests'))
from support import Case,command,agent,gitops
c=Case();c.setUp()
try:
 cfg={'components':{'shared':{'paths':['shared/**'],'checks':['shared']},'api':{'paths':['api/**'],'checks':['api'],'depends_on':['shared']},'web':{'paths':['web/**'],'checks':['web'],'depends_on':['api']}}}
 cmds={'shared':{'argv':['{python}','shared_check.py'],'inputs':['shared/**']},'api':command('shared/x.py','api/x.py',inputs=['api/**']),'web':command('shared/x.py','web/x.ts',inputs=['web/**'])}
 tasks=[agent('SEED',['api/**'],['shared','api','web']),agent('CHANGE',['shared/**'],['shared'],depends_on=['SEED'])]
 h=c.project(tasks,cmds,config=cfg,files={'shared/x.py':'ok','api/x.py':'ok','web/x.ts':'ok','shared_check.py':'from pathlib import Path\nassert Path("shared/x.py").is_file()\n'})
 c.implement(h,'SEED','a',{'api/x.py':'ok2'}); print('seed',h.verify('SEED'));h.accept('SEED')
 c.implement(h,'CHANGE','b',{'shared/x.py':'BUG'});print('change',h.verify('CHANGE'))
 print('metrics',h.last_metrics)
finally:c.tearDown();c.doCleanups()
c=Case();c.setUp()
try:
 h=c.project([agent('REL',['api/**'],['api'],release=True)],{'api':command('api/x.py'),'web':command('web/x.js')},files={'api/x.py':'ok','web/x.js':'BUG'})
 c.implement(h,'REL','a',{'api/x.py':'ok2'})
 print('release_true_tier',h.task('REL')['spec']['tier'])
 print('release_true_checks',h.required_checks('REL',h.task('REL')['spec'],h.checkpoints_for('REL')))
 print('release_true_verdict',h.verify('REL'))
finally:c.tearDown();c.doCleanups()
