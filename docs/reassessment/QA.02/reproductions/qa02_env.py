import os,sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'tests'))
from support import Case,command
from harness import incremental
c=Case();c.setUp();old=os.environ.get('LANG')
try:
 os.environ['LANG']='C'
 h=c.project([],{'locale':command(inputs=['src/**'])},files={'src/x.py':'ok','check.py':'import os\nassert os.environ.get("LANG") == "C"\n'})
 trees={'main':c.root}; h.run_checks(['locale'],trees,checkout='verification')
 os.environ['LANG']='qa02_changed'
 print('inherited_LANG_decision',incremental.decide(h,'locale',trees)['decision'])
 print('cached',h.run_checks(['locale'],trees,checkout='verification')[0]['status'])
 print('forced',h.run_checks(['locale'],trees,checkout='verification',reuse=False)[0]['status'])
finally:
 if old is None:os.environ.pop('LANG',None)
 else:os.environ['LANG']=old
 c.tearDown();c.doCleanups()
