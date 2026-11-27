"""Finish first phase after every declared camera replay; no experiment repeats."""
from common import *
import time,subprocess,os
last=-1
while True:
 complete=list((D/'qwen/runs').glob('*/complete.json'));n=len(complete)
 if n!=last:print('QWEN completed configurations',n,'/22',flush=True);last=n
 if n==22:break
 time.sleep(5)
for name,sha in read(D/'runtime-sources.json')['sha256'].items():assert digest(D/name)==sha,('Runtime changed during measurements',name)
subprocess.run([sys.executable,str(D/'validate_query.py')],check=True)
subprocess.run([sys.executable,str(D/'export_query.py')],check=True)
subprocess.run([sys.executable,str(D/'report.py'),'qwen'],check=True)
print('PHASE ONE READY FOR PUBLICATION',flush=True)
