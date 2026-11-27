"""Recompute the older LILocBench localization tables from archived coordinates."""
from verify import ROOT,rows,asfloat,check_manifest
from collections import defaultdict
import numpy as np,json,math,csv
OUT=ROOT/'verification';OUT.mkdir(exist_ok=True)
checks=[]
def stats(est,gt):
 valid=np.isfinite(gt).all(axis=1);have=np.isfinite(est).all(axis=1);sel=valid&have;N=int(valid.sum());p=np.linalg.norm(est[:,:2]-gt[:,:2],axis=1)*100;y=abs(np.rad2deg((est[:,2]-gt[:,2]+np.pi)%(2*np.pi)-np.pi))
 return dict(evaluable_poses=N,estimated_with_gt=int(sel.sum()),missing_estimates=int((valid&~have).sum()),successful_poses=int((valid&have&(p<10)&(y<4)).sum()),success_percent=100*float((valid&have&(p<10)&(y<4)).sum())/N,position_rmse_cm=float(np.sqrt(np.mean(p[sel]**2))),position_max_cm=float(p[sel].max()),position_below_5cm_percent=100*float((valid&have&(p<5)).sum())/N,position_below_10cm_percent=100*float((valid&have&(p<10)).sum())/N,yaw_rmse_deg=float(np.sqrt(np.mean(y[sel]**2))),yaw_max_deg=float(y[sel].max()),yaw_below_2deg_percent=100*float((valid&have&(y<2)).sum())/N,yaw_below_4deg_percent=100*float((valid&have&(y<4)).sum())/N)
def compare(name,actual,expected):
 for k,v in actual.items():
  if k in expected:assert math.isclose(v,float(expected[k]),rel_tol=1e-8,abs_tol=1e-6),(name,k,v,expected[k])
 checks.append(dict(table=name,**actual))
def arrays(rr,ek=('x','y','yaw'),gk=('gt_x','gt_y','gt_yaw')):
 return np.array([[asfloat(r.get(k)) for k in ek] for r in rr]),np.array([[asfloat(r.get(k)) for k in gk] for r in rr])
def reference(seq,stamps):
 a=np.load(ROOT/'repro/reference'/f'{seq}.npz');t=a['times'];gt=a['gt'].copy();gt[~a['has_gt']]=np.nan;ix=np.searchsorted(t,stamps);ix=np.clip(ix,0,len(t)-1);left=np.maximum(ix-1,0);ix=np.where(abs(t[left]-stamps)<abs(t[ix]-stamps),left,ix);assert np.max(abs(t[ix]-stamps))<1e-5;return gt[ix]
def main():
 check_manifest()
 # All 80 paired map runs, then the nine metrics in Table III mean +/- population SD.
 grouped=defaultdict(list)
 for r in rows(ROOT/'results/lilocbench-filtered-map/poses.csv.gz'):grouped[r['sequence'],r['map'],int(r['seed'])].append(r)
 assert len(grouped)==80;aggregate=defaultdict(list)
 for (seq,mp,seed),rr in grouped.items():
  est=np.array([[asfloat(r[k]) for k in ['x','y','yaw']] for r in rr]);gt=reference(seq,np.array([float(r['timestamp']) for r in rr]));aggregate[seq,mp].append(stats(est,gt))
 expected=json.loads((ROOT/'docs/lilocbench-filtered-map/metrics.json').read_text())['sequences']
 for (seq,mp),runs in aggregate.items():
  assert len(runs)==10
  for k,v in expected[seq][mp].items():
   if not isinstance(v,dict) or 'mean' not in v or k not in runs[0]:continue
   actual={'mean':float(np.mean([r[k] for r in runs])),'std':float(np.std([r[k] for r in runs],ddof=0))}
   for field in actual:assert math.isclose(actual[field],v[field],abs_tol=1e-5),(seq,mp,k,field,actual[field],v[field])
  checks.append(dict(table=f'filtered-map/{seq}/{mp}',paired_seeds=10))
 # A/B/C full trajectories and spatial comparison.
 for family in ['lilocbench-full','lilocbench-abc']:
  f=ROOT/'results'/family/'poses.csv';rr=rows(f if f.exists() else f.with_suffix('.csv.gz'));meta=json.loads((ROOT/'docs'/family/'metrics.json').read_text());groups=defaultdict(list)
  for r in rr:groups[r['branch']].append(r)
  for branch,rs in groups.items():
   if family=='lilocbench-full':
    e,g=arrays(rs);compare(f'{family}/whole/{branch}',stats(e,g),meta['whole_sequences'][branch]);selected=[r for r in rs if r['in_common_cells']=='True'];e,g=arrays(selected)
    common=meta['common_visited_cells'];target=common.get(branch,common.get('metrics',{}).get(branch,{}));compare(f'{family}/common/{branch}',stats(e,g),target)
   else:
    for region in meta['configuration']['sections']:
     x0,y0,x1,y1=region['bounds_xyxy'];sel=[r for r in rs if x0<=asfloat(r['gt_x'])<=x1 and y0<=asfloat(r['gt_y'])<=y1];e,g=arrays(sel,('estimated_x','estimated_y','estimated_yaw'));compare(f'{family}/{region["name"]}/{branch}',stats(e,g),meta['sections'][region['name']][branch])
 # 51 s Qwen/Gemma and 1 Hz / 5 Hz sections, freshly initialized per segment.
 for family in ['lilocbench-qwen-gemma','lilocbench-rgb-rate']:
  meta=json.loads((ROOT/'docs'/family/'metrics.json').read_text());paths={p.parent.name:p for p in (ROOT/'results'/family).glob('*/poses.json')}
  for branch,path in paths.items():
   records=json.loads(path.read_text());t=np.array([r['timestamp'] for r in records]);est=np.array([r['pose'] for r in records]);gt=reference('lt_changes_0',t)
   if family=='lilocbench-qwen-gemma':compare(f'{family}/{branch}',stats(est,gt),meta['metrics'][{'A':'unfiltered','B':'qwen','C':'gemma'}[branch]])
   else:
    for region,sel in [('whole',np.ones(len(t),bool)),('room',gt[:,1]<-5),('corridor',gt[:,1]>=-5)]:
     if branch in meta['sections'][region]:compare(f'{family}/{region}/{branch}',stats(est[sel],gt[sel]),meta['sections'][region][branch])
 # Sequential matcher families: per-row GT and estimates, with the published coverage/room masks.
 for family in ['lilocbench-tracking','lilocbench-relocalization','lilocbench-ablations','lilocbench-temporal-cells']:
  folder=ROOT/'docs'/family;rr=rows(folder/'poses.csv');summary=folder/('localization.csv' if family=='lilocbench-temporal-cells' else 'summary.csv');expectedrows=rows(summary)
  for s in expectedrows:
   case=s.get('case');region=s.get('region');selected=[r for r in rr if (case is None or r['case']==case) and r['has_gt']=='True' and (r.get('covered','True')=='True') and (region!='room' or r['room']=='True')]
   if not selected:continue
   e,g=arrays(selected,('x','y','yaw_rad'),('gt_x','gt_y','gt_yaw_rad'));actual=stats(e,g);compare(f'{family}/{case}/{region}',dict(N=actual['evaluable_poses'],n=actual['successful_poses'],success_percent=actual['success_percent']),s)
 # Independent scan matcher and the older short reverse experiment.
 for family in ['lilocbench-scan-to-map','lilocbench-reverse-short']:
  folder=ROOT/'docs'/family;rr=rows(folder/'poses.csv');summary=rows(folder/('summary.csv' if family.endswith('scan-to-map') else 'localization.csv'))
  for target in summary:
   sel=[r for r in rr if r['variant']==target['variant'] and (not target.get('kind') or r.get('kind')==target['kind']) and r['has_gt']=='True' and (target['region']!='room' or r['room']=='True') and (target['region']!='route' or r['group']=='route')]
   e,g=arrays(sel,('x','y','yaw_rad' if family.endswith('scan-to-map') else 'yaw'),('gt_x','gt_y','gt_yaw_rad' if family.endswith('scan-to-map') else 'gt_yaw'));e=np.where(np.array([r.get('accepted','True')=='True' for r in sel])[:,None],e,np.nan) if family.endswith('scan-to-map') else e;a=stats(e,g);compare(f'{family}/{target["variant"]}/{target["region"]}',dict(n=a['successful_poses'],N=a['evaluable_poses'],success_percent=a['success_percent']),target)
 # 25 November's 15 map/localizer combinations on all three evaluation regions.
 folder=ROOT/'results/25.11.26';grouped=defaultdict(list)
 for r in rows(folder/'poses-errors.csv.gz'):grouped[r['map'],r['method']].append(r)
 for target in rows(folder/'driving-summary.csv'):
  rr=grouped[target['map'],target['method']];region=target['region'];rr=[r for r in rr if r['has_gt']=='True' and (r['covered']=='False' if region=='outside' else r['covered']=='True') and (region!='room' or r['room']=='True')];e=np.array([[asfloat(r[k]) for k in ['x','y','yaw_rad']] for r in rr]);g=reference('static_0',np.array([float(r['timestamp']) for r in rr]));a=stats(e,g);compare(f'25.11.26/{target["map"]}/{target["method"]}/{region}',dict(n=a['successful_poses'],N=a['evaluable_poses'],missing=a['missing_estimates'],rmse_position_cm=a['position_rmse_cm'],rmse_yaw_deg=a['yaw_rmse_deg']),target)
 # Full reverse/forward AMCL: all 280 stored seed outputs, plus 28 aggregate rows.
 import gzip
 reverse=json.loads((ROOT/'results/lilocbench-reverse/metrics.json').read_text())
 for key,expectedruns in reverse['runs'].items():
  case,scenario,mode=key.split('/');seq='static_0' if case.startswith('reverse-') else 'lt_changes_0';arr=np.load(ROOT/'repro/reference'/f'{seq}.npz');gt=arr['gt'].copy();gt[~arr['has_gt']]=np.nan;actualruns=[]
  with gzip.open(ROOT/'repro/reference/reverse'/(key.replace('/','--')+'.jsonl.gz'),'rt') as f:
   for j,line in enumerate(f):
    record=json.loads(line);assert record['seed']==42+j;rr=record['poses'];assert len(rr)==len(gt) and all(abs(float(r['timestamp'])-float(t))<1e-6 for r,t in zip(rr,arr['times']));est=np.array([r['pose'] if r['pose'] is not None else [np.nan]*3 for r in rr]);a=stats(est,gt);compare(f'reverse/{key}/{42+j}',a,expectedruns[j]);actualruns.append(a)
  assert len(actualruns)==10
  for k,target in reverse['aggregate'][key].items():
   if k not in actualruns[0]:continue
   for field,value in [('mean',np.mean([a[k] for a in actualruns])),('std',np.std([a[k] for a in actualruns],ddof=0))]:assert math.isclose(float(value),target[field],rel_tol=1e-8,abs_tol=1e-6),(key,k,field,value,target[field])
  checks.append(dict(table='reverse/aggregate/'+key,seeds=10))
 # Independent 30-second global localization episodes, including 1-second stability.
 globalgroups=defaultdict(list)
 for r in rows(ROOT/'results/25.11.26/global-poses.csv.gz'):globalgroups[r['map'],r['method'],int(r['episode'])].append(r)
 def stable(rr,confident=False):
  start=None;stamps=np.array([float(r['timestamp']) for r in rr]);g=reference('static_0',stamps)
  for r,gtrow in zip(rr,g):
   e=np.array([asfloat(r[k]) for k in ['x','y','yaw_rad']]);good=np.isfinite(e).all() and np.isfinite(gtrow).all() and np.linalg.norm(e[:2]-gtrow[:2])<.1 and abs(np.rad2deg((e[2]-gtrow[2]+np.pi)%(2*np.pi)-np.pi))<4 and (not confident or r['uncertain']=='False')
   if good:
    if start is None:start=float(r['elapsed_s'])
    if float(r['elapsed_s'])-start>=1:return start,float(r['elapsed_s'])
   else:start=None
  return None,None
 times=defaultdict(list)
 for target in rows(ROOT/'results/25.11.26/global-episodes.csv'):
  key=target['map'],target['method'],int(target['episode']);rr=globalgroups[key];start,end=stable(rr);cs,ce=stable(rr,True);assert (end is not None)==(target['success']=='True');assert (ce is not None)==(target['confident_success']=='True')
  if end is not None:
   compare('global/'+str(key),dict(time_to_stable_confirmation_s=end,stable_start_s=start),target);times[key[:2]].append(end)
  else:checks.append(dict(table='global/'+str(key),censored=True))
 for target in rows(ROOT/'results/25.11.26/global-summary.csv'):
  tt=times[target['map'],target['method']];actual=dict(n=len(tt),N=10,success_percent=10*len(tt),censored=10-len(tt))
  if tt:actual.update(time_median_s=float(np.median(tt)),time_p95_s=float(np.percentile(tt,95)))
  compare('global-summary/'+target['map']+'/'+target['method'],actual,target)
 (OUT/'older-validation.json').write_text(json.dumps(dict(passed=True,paired_filtered_map_runs=80,reverse_amcl_runs=280,tables_checked=len(checks),checks=checks),indent=2)+'\n');print('OLDER TABLES VERIFIED:',len(checks),'including all 80 paired map runs')
if __name__=='__main__':main()
