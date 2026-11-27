"""Freeze common visited-room mask before examining localization errors."""
from common import *
import shutil
REGIONS={'corridor':[-9.,-5.1,11.7,-2.55],'upper_west':[-8.85,-2.55,-5.05,2.75],'upper_mid':[.8,-2.55,4.8,-.3],'lower_west':[-5.6,-9.2,-2.5,-5.1],'lower_mid':[-2.5,-11.1,5.1,-5.1],'lower_east':[5.1,-11.,11.8,-5.1]}
def inside(x,b):return (x[:,0]>=b[0])&(x[:,1]>=b[1])&(x[:,0]<=b[2])&(x[:,1]<=b[3])
def prepare():
 assert not (D/'protocol.json').exists(),'Already frozen'
 q=dict(np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz'));m=dict(np.load(ROOT/'data/lilocbench-filtered-map/lt_changes_0/raw.npz'));old=list(csv.DictReader((ROOT/'docs/lilocbench-relocalization/scan-coverage.csv').open()));covered=np.array([r['covered']=='True' for r in old]);selected=np.zeros(len(q['times']),bool);labels=np.full(len(selected),'outside_visited_regions',object);counts={}
 for name,b in REGIONS.items():
  mp=m['has_gt']&inside(m['gt'],b);qp=q['has_gt']&inside(q['gt'],b);assert mp.sum()>0 and qp.sum()>0;selected|=qp;labels[qp]=name;counts[name]=dict(mapping_robot_poses=int(mp.sum()),query_robot_poses=int(qp.sum()))
 valid=q['has_gt']&np.isfinite(q['gt']).all(axis=1);selected&=covered&valid
 rows=[dict(scan_index=i,timestamp=float(t),has_gt=bool(valid[i]),old_covered=bool(covered[i]),visited_region=labels[i],included=bool(selected[i])) for i,t in enumerate(q['times'])];csvwrite(D/'evaluation-mask.csv',rows)
 cfg=read(OLD/'protocol.json');cfg.update(methods=METHODS,camera_modes=MODES,global_test=False,phase_order=['qwen_publish','gemma_reclassify_rebuild_publish'],primary_camera_mode='front_1hz');cfg['controller']['bonus_lidar_weight']=.3;cfg['success']['coverage']='old common-known coverage intersect manually partitioned rooms/corridor with actual mapping and test robot visits';cfg['success']['N']=int(selected.sum());cfg['success']['mask_sha256']=digest(D/'evaluation-mask.csv');cfg['query_worker']=dict(cameras_sequential=True,mode_schedules_hz={'front_1hz':1,'three_1hz':1,'three_5hz':5},busy_policy='one worker per treatment, drop scheduled groups captured before previous group masks and projection are ready; no queue; all cameras in group share availability at group completion',detector='Florence full native <OD>, same as prior fixed-observation extraction',fixed_classes=['door','window','radiator','cabinet'],max_age_s=1.5)
 cfg['evaluation_regions']=REGIONS;cfg['region_visit_audit']=counts;cfg['no_resets']=True;cfg['new_query_gt_used']=False;cfg['motion_sha256']='3cb3e20e63265064d14162337de283bfb6f6f557e30fdf95a7d6b4d37e8d41b8';write(D/'protocol.json',cfg)
 shutil.copytree(OLD/'maps',D/'qwen/maps',dirs_exist_ok=True,symlinks=True);shutil.copy(OLD/'objects.json',D/'qwen/objects.json')
 f=D/'query/front_1hz';f.mkdir(parents=True,exist_ok=True);shutil.copy(OLD/'fixed-observations.json',f/'fixed-observations.json');write(f/'reuse.json',dict(source='results/25.11.26/fixed-observations.json',sha256=digest(f/'fixed-observations.json'),original_inference_measured=True,source_masks='results/25.11.26/mask_cache',source_detections='results/21.11.26/03_online_scan/detections'))
 import matplotlib;matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib.patches import Rectangle
 grid=np.load(OLD/'maps/original/occupancy.npy');fig,ax=plt.subplots(figsize=(13,9));ax.imshow(np.where(grid==100,0,np.where(grid==0,1,.7)),origin='lower',extent=[-25,25,-25,25],cmap='gray',vmin=0,vmax=1);ax.plot(m['gt'][m['has_gt'],0],m['gt'][m['has_gt'],1],c='royalblue',lw=1,label='mapping robot path');ax.scatter(q['gt'][valid&~selected,0],q['gt'][valid&~selected,1],s=3,c='gray',label='excluded test poses');ax.scatter(q['gt'][selected,0],q['gt'][selected,1],s=2,c='limegreen',label=f'included test poses N={selected.sum()}')
 for name,b in REGIONS.items():ax.add_patch(Rectangle(b[:2],b[2]-b[0],b[3]-b[1],fill=False,edgecolor='purple',lw=.8));ax.text((b[0]+b[2])/2,(b[1]+b[3])/2,name,fontsize=7)
 ax.set(xlim=(-14,18),ylim=(-15,4),aspect='equal');ax.legend();fig.tight_layout();fig.savefig(D/'evaluation-mask.png',dpi=150);plt.close(fig);print('FROZEN N',selected.sum(),'removed from old',int((covered&valid&~selected).sum()),counts)
if __name__=='__main__':prepare()
