"""Independently recompute published pose metrics; never run inference or trust success flags."""
from pathlib import Path
import argparse,csv,gzip,hashlib,json,math
from collections import defaultdict
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def rows(path):
 with (gzip.open(path,'rt') if str(path).endswith('.gz') else Path(path).open()) as f:return list(csv.DictReader(f))
def check_manifest(prefixes=None):
 manifest=json.loads((ROOT/'repro/frozen.sha256.json').read_text())
 for name,digest in manifest.items():
  if prefixes and not any(name.startswith(p) for p in prefixes):continue
  if sha(ROOT/name)!=digest:raise ValueError('Frozen input changed: '+name)
 evaluator=json.loads((ROOT/'repro/reference/evaluator-source.json').read_text())
 assert sha(ROOT/'repro/reference/evaluate.py')==evaluator['sha256'],'Official evaluator changed'
 return len(manifest)
def asfloat(v):return float(v) if v not in ['',None] else np.nan
def metrics(est,gt,inc):
 finite=np.isfinite(est).all(axis=1);valid=np.isfinite(gt).all(axis=1);pos=np.linalg.norm(est[:,:2]-gt[:,:2],axis=1)*100;yaw=abs(np.rad2deg((est[:,2]-gt[:,2]+np.pi)%(2*np.pi)-np.pi));choose=inc&finite&valid
 return dict(n=int((inc&finite&valid&(pos<10)&(yaw<4)).sum()),N=int(inc.sum()),missing=int((inc&~finite).sum()),rmse_position_cm=float(np.sqrt(np.mean(pos[choose]**2))),p95_position_cm=float(np.percentile(pos[choose],95)),rmse_yaw_deg=float(np.sqrt(np.mean(yaw[choose]**2))),p95_yaw_deg=float(np.percentile(yaw[choose],95)))
def compare(got,expected,mapping=None):
 for k in got:
  target=(mapping or {}).get(k,k)
  if target in expected:
   assert math.isclose(got[k],float(expected[target]),rel_tol=1e-10,abs_tol=1e-8),(k,got[k],expected[target])
def verify(out):
 count=check_manifest();D=ROOT/'results/26.11.26';a=np.load(ROOT/'repro/fixtures/static_0/raw.npz');gt=a['gt'].copy();gt[~a['has_gt']]=np.nan;t=a['times'];maskrows=rows(D/'evaluation-mask.csv');inc=np.array([r['included']=='True' for r in maskrows]);assert len(t)==len(inc)==8982 and inc.sum()==6748
 assert all(int(r['scan_index'])==i and float(r['timestamp'])==float(t[i]) for i,r in enumerate(maskrows))
 output=[];traces={};corridor_counts=[]
 for phase,folder,keynames in [('qwen',D/'qwen',['map','method','camera_mode']),('gemma',D/'gemma',['map','method','camera_mode']),('front_primary',D/'05_front_primary_gemma',['variant'])]:
  grouped=defaultdict(list)
  for r in rows(folder/'poses-errors.csv.gz'):grouped[tuple(r[k] for k in keynames)].append(r)
  expected={tuple(r[k] for k in keynames):r for r in rows(folder/'summary.csv')}
  assert grouped.keys()==expected.keys();assert len(grouped)==(4 if phase=='front_primary' else 22)
  for key,rr in grouped.items():
   assert len(rr)==8982 and all(int(r['scan_index'])==i and float(r['timestamp'])==float(t[i]) for i,r in enumerate(rr))
   assert all((r['included']=='True')==bool(inc[i]) for i,r in enumerate(rr))
   est=np.array([[asfloat(r.get(k)) for k in ['x','y','yaw_rad']] for r in rr]);assert not np.isfinite(est[0]).any()
   got=metrics(est,gt,inc);compare(got,expected[key],{'rmse_position_cm':'position_rmse_cm','p95_position_cm':'position_p95_cm','rmse_yaw_deg':'yaw_rmse_deg','p95_yaw_deg':'yaw_p95_deg'} if phase=='front_primary' else None)
   compare({'percent':100*got['n']/got['N']},expected[key])
   if phase=='front_primary':
    hall=inc&np.array([r['visited_region']=='corridor' for r in maskrows]);finite=np.isfinite(est).all(axis=1);large=hall&finite&(np.linalg.norm(est[:,:2]-gt[:,:2],axis=1)>1);first=np.flatnonzero(large)
    actual=dict(corridor_reference_poses=int(hall.sum()),corridor_errors_over_1m=int(large.sum()),corridor_error_episodes=int((large&~np.r_[False,large[:-1]]).sum()),corridor_missing=int((hall&~finite).sum()))
    if len(first):actual.update(first_corridor_error_scan=int(first[0]),first_corridor_error_s=float(t[first[0]]-t[0]))
    compare(actual,expected[key]);corridor_counts.append(actual['corridor_errors_over_1m'])
   output.append(dict(phase=phase,case='/'.join(key),**got));traces[phase,key]=got
 wanted=[5405,4960,3941,5332]
 for key,n in zip(['front','three','corrected','corrected_tracking'],wanted):assert traces['front_primary',(key,)]['n']==n
 paired=rows(D/'qwen-gemma.csv');assert len(paired)==22
 for r in paired:
  key=tuple(r[k] for k in ['map','method','camera_mode']);q=traces['qwen',key];g=traces['gemma',key]
  # Field names are kept in the original publication and checked below.
  expected_pair=dict(qwen_n=q['n'],gemma_n=g['n'],N=6748,qwen_percent=100*q['n']/6748,gemma_percent=100*g['n']/6748,delta_percentage_points=100*(g['n']-q['n'])/6748,qwen_missing=q['missing'],gemma_missing=g['missing'],qwen_p95_position_cm=q['p95_position_cm'],gemma_p95_position_cm=g['p95_position_cm'],qwen_p95_yaw_deg=q['p95_yaw_deg'],gemma_p95_yaw_deg=g['p95_yaw_deg'])
  for field,value in expected_pair.items():assert math.isclose(value,float(r[field]),rel_tol=1e-10,abs_tol=1e-8),(field,value,r[field])
 out.mkdir(parents=True,exist_ok=True)
 with (out/'recomputed.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(output[0]));w.writeheader();w.writerows(output)
 result=dict(passed=True,frozen_files=count,configurations=len(output),comparison_rows=len(paired),scans_per_configuration=8982,N=6748,front_primary_counts=wanted,corridor_errors_over_1m=corridor_counts,thresholds='position < 10 cm AND abs(wrapped yaw) < 4 degrees',missing='failure',reference='frozen raw GT, no alignment',inference_runs=0)
 (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2));return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'verification');args=p.parse_args();verify(args.output)
