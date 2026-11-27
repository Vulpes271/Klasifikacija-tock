"""Regenerate figures from frozen poses without inference, maps or Git history reconstruction."""
from pathlib import Path
import sys,os
if sys.version_info >= (3,14):
 raise SystemExit('Use lilocbench-florence:20261126 for plotting (Python 3.11); see README.')
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import importlib.util,shutil,numpy as np
from verify import ROOT,rows,asfloat,verify
from materialize import materialize
materialize();verify(ROOT/'verification')
D=ROOT/'results/26.11.26';sys.path[:0]=[str(D),str(ROOT)]
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
m=module('saved_report',D/'report.py');a=np.load(ROOT/'repro/fixtures/static_0/raw.npz');gt=a['gt'];valid=a['has_gt'];inc=np.array([r['included']=='True' for r in rows(D/'evaluation-mask.csv')]);out=ROOT/'verification/figures';out.mkdir(parents=True,exist_ok=True)
# Both archives must be visible to the original renderer so Qwen and Gemma
# use one extent including all large drifts, rather than clipping to GT bounds.
for phase in ['qwen','gemma']:
 (out/phase).mkdir(exist_ok=True)
 shutil.copyfile(D/phase/'poses-errors.csv.gz',out/phase/'poses-errors.csv.gz')
for phase in ['qwen','gemma']:
 from collections import defaultdict
 grouped=defaultdict(list)
 for r in rows(D/phase/'poses-errors.csv.gz'):grouped[tuple(r[k] for k in ['map','method','camera_mode'])].append(r)
 traces={}
 for key,rr in grouped.items():
  est=np.array([[asfloat(r[k]) for k in ['x','y','yaw_rad']] for r in rr]);traces[key]=(est,np.linalg.norm(est[:,:2]-gt[:,:2],axis=1)*100,np.isfinite(est).all(axis=1))
 import shutil
 dest=out/phase;dest.mkdir(exist_ok=True);shutil.copytree(D/phase/'maps',dest/'maps',dirs_exist_ok=True);shutil.copyfile(D/phase/'objects.json',dest/'objects.json');m.D=out;m.plot(phase,traces,gt,valid,inc)
print('Figures:',out)

primary=D/'05_front_primary_gemma';sys.path.insert(0,str(primary));m=module('primary_plots',primary/'report_results.py');dest=out/'front-primary';dest.mkdir(exist_ok=True);shutil.copytree(primary/'new/maps',dest/'new/maps',dirs_exist_ok=True);shutil.copyfile(primary/'objects.json',dest/'objects.json');m.D=dest;grouped=defaultdict(list)
for r in rows(primary/'poses-errors.csv.gz'):grouped[r['variant']].append(r)
traces={}
for key,rr in grouped.items():
 est=np.array([[asfloat(r[k]) for k in ['x','y','yaw_rad']] for r in rr]);traces[key]=(est,np.linalg.norm(est[:,:2]-gt[:,:2],axis=1)*100,np.isfinite(est).all(axis=1))
m.plots(traces,gt,valid,inc)
