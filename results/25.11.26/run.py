"""One pass per new configuration; same scans, wheel odometry and unknown starts."""
from pathlib import Path
import sys,time,copy,hashlib,os,csv,multiprocessing
from concurrent.futures import ProcessPoolExecutor,as_completed
import numpy as np
import yaml
D=Path(__file__).resolve().parent;ROOT=D.parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(D))
from common import *
from adaptive import AdaptiveTracker,FixedEvidence
from maintenance.run_confirmed_relocalization import ConfirmingTracker
from maintenance.run_scan_to_map import CorrelativeMatcher
from maintenance.run_reverse_short import points,deltas,wrap
from llm_object_classifier.localization_pilot import transform_tree

FIELDS=['scan_index','timestamp','x','y','yaw_rad','uncertain','lidar_weight','odometry_weight','lidar_strong','semantic_matches','semantic_strong','semantic_residual_m','semantic_source_timestamp','strong_streak','known_area','state','processing_s']
def load_data():
    a=np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz');return {k:a[k] for k in ['times','ranges','odom']}
def wheel_motion(odom):
    motion=deltas(odom,True)
    expected=read(ROOT/'repro/motion.json')['motion_sha256']
    assert np.count_nonzero(motion)>0 and hashlib.sha256(motion.tobytes()).hexdigest()==expected,'Odometry differs from frozen baseline'
    return motion

def tracker(name,method,start):
    cfg=read(D/'protocol.json');base=copy.deepcopy(cfg['matcher']);base['acceptance']=cfg['tracking']['global_acceptance'];grid=np.load(D/'maps'/name/'occupancy.npy');matcher=CorrelativeMatcher(grid,base);bounds=base['allowed_xyxy'];step=base['coarse']['xy_step_m'];cand=np.array(np.meshgrid(np.arange(bounds[0],bounds[2]+1e-7,step),np.arange(bounds[1],bounds[3]+1e-7,step),np.deg2rad(np.arange(-180,180,base['coarse']['yaw_step_deg'])),indexing='ij')).reshape(3,-1).T
    if method=='baseline':return ConfirmingTracker(matcher,cfg['tracking'],cand,cfg['confirmation'])
    evidence=FixedEvidence(D/'maps'/name/'objects.json') if method=='adaptive_objects' else None
    return AdaptiveTracker(matcher,cfg['tracking'],cand,cfg['confirmation'],cfg['controller'],evidence,start)
def execute(name,method,kind):
    cfg=read(D/'protocol.json');dest=D/'runs'/kind/f'{name}-{method}';dest.mkdir(parents=True,exist_ok=True);assert not (dest/'complete.json').exists(),'Completed configuration must not be repeated';a=load_data();laser=read(ROOT/'data/lilocbench-filtered-map/static_0/raw.json')['laser'];transform=transform_tree(yaml.safe_load((ROOT/cfg['matcher']['calibration']).read_text()))('base_link','scan_front_link');motion=wheel_motion(a['odom']);rows=[];global_rows=[];total=time.perf_counter()
    if kind=='driving':episodes=[(None,0,len(a['times']))]
    else:episodes=[(n,i,int(np.searchsorted(a['times'],a['times'][i]+30,side='right'))) for n,i in enumerate(cfg['global_start_indices'])]
    for episode,start,end in episodes:
        engine=tracker(name,method,float(a['times'][start]));records=[]
        for i in range(start,end):
            tick=time.perf_counter();engine.current_odom=a['odom'][i];pts=points(a['ranges'][i],laser,transform,a['ranges'].shape[1]);delta=np.zeros(3) if i==start else motion[i];r=engine.step(float(a['times'][i]),pts,delta);pose=r['pose'];row=dict(scan_index=i,timestamp=float(a['times'][i]),x=float(pose[0]) if pose is not None else None,y=float(pose[1]) if pose is not None else None,yaw_rad=float(pose[2]) if pose is not None else None,uncertain=bool(r['uncertain']),lidar_weight=r.get('lidar_weight',1. if r['match_accepted'] else 0.),odometry_weight=r.get('odometry_weight',0. if r['match_accepted'] else 1.),lidar_strong=r.get('lidar_strong',r['match_accepted']),semantic_matches=r.get('semantic_matches',0),semantic_strong=r.get('semantic_strong',False),semantic_residual_m=r.get('semantic_residual_m'),semantic_source_timestamp=r.get('semantic_source_timestamp'),strong_streak=r.get('strong_streak'),known_area=r.get('known_area',not r['uncertain']),state=r['state'],processing_s=time.perf_counter()-tick)
            if kind=='global':row=dict(episode=episode,start_scan=start,elapsed_s=float(a['times'][i]-a['times'][start]),**row)
            records.append(row)
            if kind=='driving' and (i+1)%2000==0:print(name,method,i+1,'/',len(a['times']),flush=True)
        if kind=='driving':rows=records
        else:global_rows+=records
        if kind=='global':print(name,method,'episode',episode+1,'/',len(episodes),flush=True)
    csvwrite(dest/'poses.csv',rows if kind=='driving' else global_rows);write(dest/'complete.json',dict(map=name,method=method,kind=kind,wall_s=time.perf_counter()-total,scans=len(rows) if kind=='driving' else len(global_rows),initial_pose_provided=False,query_gt_read=False,map_sha256=digest(D/'maps'/name/'occupancy.npy'),objects_sha256=digest(D/'maps'/name/'objects.json'),motion_sha256=hashlib.sha256(motion.tobytes()).hexdigest()))
    return dict(map=name,method=method,kind=kind,wall_s=time.perf_counter()-total)

def reuse_driving():
    cfg=read(D/'protocol.json');prior=read(ROOT/'docs/lilocbench-relocalization/protocol.json');assert prior['tracking']==cfg['tracking'] and prior['matcher']==cfg['matcher'];assert prior['source_sha256']==digest(ROOT/'maintenance/run_confirmed_relocalization.py');assert prior['tracking_source_sha256']==digest(ROOT/'maintenance/run_sequential_scan_to_map.py')
    for name in MAPS:
        folder=ROOT/('results/21.11.26/02_tracking/localization/tracked' if name=='tracked' else 'data/lilocbench-relocalization/full');audit=read(folder/f'{name}-wheel_odometry-audit.json');assert audit['scan_sha256']==cfg['hashes']['data/lilocbench-filtered-map/static_0/raw.npz'];assert audit['map_sha256']==digest(D/'maps'/name/'occupancy.npy');raw=list(csv.DictReader((folder/f'{name}-wheel_odometry.csv').open()));rows=[]
        for r in raw:
            present=r['has_estimate']=='True';accepted=r['match_accepted']=='True';uncertain=r['uncertain']=='True';rows.append(dict(scan_index=int(r['scan_index']),timestamp=float(r['timestamp']),x=float(r['x']) if present else None,y=float(r['y']) if present else None,yaw_rad=float(r['yaw_rad']) if present else None,uncertain=uncertain,lidar_weight=1. if accepted else 0.,odometry_weight=0. if accepted else 1.,lidar_strong=accepted,semantic_matches=0,semantic_strong=False,semantic_residual_m=None,semantic_source_timestamp=None,strong_streak=None,known_area=not uncertain,state=r['state'],processing_s=float(r['processing_s'])))
        dest=D/'runs/driving'/f'{name}-baseline';dest.mkdir(parents=True,exist_ok=True);
        if (dest/'complete.json').exists():
            assert read(dest/'complete.json')['source_csv_sha256']==digest(folder/f'{name}-wheel_odometry.csv');continue
        csvwrite(dest/'poses.csv',rows);write(dest/'complete.json',dict(map=name,method='baseline',kind='driving',reused=True,scans=len(rows),query_gt_read=False,map_sha256=audit['map_sha256'],source_csv_sha256=digest(folder/f'{name}-wheel_odometry.csv'),motion_sha256=audit['motion_sha256']))

def smoke():
    a=load_data();cfg=read(D/'protocol.json');laser=read(ROOT/'data/lilocbench-filtered-map/static_0/raw.json')['laser'];transform=transform_tree(yaml.safe_load((ROOT/cfg['matcher']['calibration']).read_text()))('base_link','scan_front_link');motion=wheel_motion(a['odom'])
    baseline=list(csv.DictReader((D/'runs/driving/three-baseline/poses.csv').open()))
    for method in METHODS:
        t=tracker('three',method,float(a['times'][0]))
        for i in range(120):t.current_odom=a['odom'][i];r=t.step(float(a['times'][i]),points(a['ranges'][i],laser,transform,a['ranges'].shape[1]),motion[i]);assert r['pose'] is None or np.isfinite(r['pose']).all();
        if method=='baseline':
            expected=baseline[119];assert r['pose'] is not None and np.allclose(r['pose'],[float(expected[k]) for k in ['x','y','yaw_rad']],atol=1e-12,rtol=0)
    write(D/'smoke.json',dict(passed=True,scans_per_method=120,methods=METHODS))

def main():
    kind=sys.argv[1]
    if kind=='smoke':smoke();return
    assert read(D/'smoke.json')['passed']
    if kind in ['driving','all']:
        reuse_driving();tasks=[(m,s,'driving') for m in MAPS for s in METHODS if s!='baseline']
        if kind=='all':tasks += [(m,s,'global') for m in MAPS for s in METHODS]
    else:tasks=[(m,s,kind) for m in MAPS for s in METHODS]
    with ProcessPoolExecutor(max_workers=read(D/'protocol.json')['workers'],mp_context=multiprocessing.get_context('fork')) as pool:
        futures={pool.submit(execute,*t):t for t in tasks}
        for f in as_completed(futures):print('COMPLETE',f.result(),flush=True)
if __name__=='__main__':main()
