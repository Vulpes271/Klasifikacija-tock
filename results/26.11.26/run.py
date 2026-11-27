"""Continuous 8982-scan replays, no resets and no reference-pose input."""
from common import *
from adaptive import AdaptiveTracker,FixedEvidence
import copy,time,yaml,shutil,multiprocessing
from concurrent.futures import ProcessPoolExecutor,as_completed
from maintenance.run_confirmed_relocalization import ConfirmingTracker
from maintenance.run_scan_to_map import CorrelativeMatcher
from maintenance.run_reverse_short import points,deltas
from llm_object_classifier.localization_pilot import transform_tree
FIELDS=['scan_index','timestamp','x','y','yaw_rad','uncertain','lidar_weight','odometry_weight','lidar_strong','semantic_matches','semantic_strong','semantic_residual_m','semantic_source_timestamp','strong_streak','known_area','state','processing_s']
def wheel_motion(odom):
 motion=deltas(odom,True);assert np.count_nonzero(motion)>0 and hashlib.sha256(motion.tobytes()).hexdigest()==read(D/'protocol.json')['motion_sha256'];return motion
def tracker(phase,name,method,mode,start):
 cfg=read(D/'protocol.json');base=copy.deepcopy(cfg['matcher']);base['acceptance']=cfg['tracking']['global_acceptance'];matcher=CorrelativeMatcher(np.load(D/phase/'maps'/name/'occupancy.npy'),base);b=base['allowed_xyxy'];step=base['coarse']['xy_step_m'];cand=np.array(np.meshgrid(np.arange(b[0],b[2]+1e-7,step),np.arange(b[1],b[3]+1e-7,step),np.deg2rad(np.arange(-180,180,base['coarse']['yaw_step_deg'])),indexing='ij')).reshape(3,-1).T
 if method=='baseline':return ConfirmingTracker(matcher,cfg['tracking'],cand,cfg['confirmation'])
 evidence=FixedEvidence(D/phase/'maps'/name/'objects.json',D/'query'/mode/'fixed-observations.json') if method in ['adaptive_objects','adaptive_objects_bonus'] else None
 return AdaptiveTracker(matcher,cfg['tracking'],cand,cfg['confirmation'],cfg['controller'],evidence,start,bonus=method=='adaptive_objects_bonus')
def execute(phase,name,method,mode='front_1hz',limit=None):
 cfg=read(D/'protocol.json');dest=D/phase/'runs'/f'{name}-{method}-{mode}';dest.mkdir(parents=True,exist_ok=True)
 if (dest/'complete.json').exists():return dict(reused_completed=str(dest))
 a=np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz');a={k:a[k] for k in ['times','ranges','odom']};laser=read(ROOT/'data/lilocbench-filtered-map/static_0/raw.json')['laser'];transform=transform_tree(yaml.safe_load((ROOT/cfg['matcher']['calibration']).read_text()))('base_link','scan_front_link');motion=wheel_motion(a['odom']);engine=tracker(phase,name,method,mode,float(a['times'][0]));rows=[];tick=time.perf_counter()
 for i in range(len(a['times']) if limit is None else limit):
  start=time.perf_counter();engine.current_odom=a['odom'][i];r=engine.step(float(a['times'][i]),points(a['ranges'][i],laser,transform,a['ranges'].shape[1]),motion[i]);pose=r['pose'];row=dict(scan_index=i,timestamp=float(a['times'][i]),x=float(pose[0]) if pose is not None else None,y=float(pose[1]) if pose is not None else None,yaw_rad=float(pose[2]) if pose is not None else None,uncertain=bool(r['uncertain']),lidar_weight=r.get('lidar_weight',1. if r['match_accepted'] else 0.),odometry_weight=r.get('odometry_weight',0. if r['match_accepted'] else 1.),lidar_strong=r.get('lidar_strong',r['match_accepted']),semantic_matches=r.get('semantic_matches',0),semantic_strong=r.get('semantic_strong',False),semantic_residual_m=r.get('semantic_residual_m'),semantic_source_timestamp=r.get('semantic_source_timestamp'),strong_streak=r.get('strong_streak'),known_area=r.get('known_area',not r['uncertain']),state=r['state'],processing_s=time.perf_counter()-start);rows.append(row)
  if (i+1)%2000==0:print(phase,name,method,mode,i+1,flush=True)
 csvwrite(dest/('smoke.csv' if limit else 'poses.csv'),rows);meta=dict(phase=phase,map=name,method=method,camera_mode=mode,scans=len(rows),wall_s=time.perf_counter()-tick,query_gt_used=False,initial_pose_provided=False,no_resets=True,map_sha256=digest(D/phase/'maps'/name/'occupancy.npy'),objects_sha256=digest(D/phase/'maps'/name/'objects.json'),motion_sha256=hashlib.sha256(motion.tobytes()).hexdigest());write(dest/('smoke.json' if limit else 'complete.json'),meta);return meta

def reuse_qwen():
 for name in MAPS:
  for method in METHODS[:3]:
   source=OLD/'runs/driving'/f'{name}-{method}';dest=D/'qwen/runs'/f'{name}-{method}-front_1hz';dest.mkdir(parents=True,exist_ok=True);assert read(source/'complete.json')['map_sha256']==digest(D/'qwen/maps'/name/'occupancy.npy');assert read(source/'complete.json')['motion_sha256']==read(D/'protocol.json')['motion_sha256'];shutil.copy(source/'poses.csv',dest/'poses.csv');write(dest/'complete.json',{**read(source/'complete.json'),'reuse_source':str(source.relative_to(ROOT)),'reused':True})
def main():
 phase=sys.argv[1];what=sys.argv[2]
 if what=='smoke':print(execute(phase,'three','adaptive_objects_bonus',limit=120));return
 if phase=='qwen':reuse_qwen()
 tasks=[]
 if what in ['maps','all']:tasks=[(phase,m,s,'front_1hz') for m in MAPS for s in (['adaptive_objects_bonus'] if phase=='qwen' else METHODS)]
 if what in ['cameras','all']:tasks += [(phase,'three','adaptive_objects_bonus',mode) for mode in MODES[1:]]
 with ProcessPoolExecutor(max_workers=4,mp_context=multiprocessing.get_context('fork')) as pool:
  futures=[pool.submit(execute,*t) for t in tasks]
  for f in as_completed(futures):print('COMPLETE',f.result(),flush=True)
if __name__=='__main__':main()
