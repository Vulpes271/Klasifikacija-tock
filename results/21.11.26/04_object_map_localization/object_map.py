"""Build auditable map-side object hypotheses from stored three-camera evidence."""
from pathlib import Path
import csv,json,re,sys,time
from functools import lru_cache
import numpy as np
from PIL import Image
import yaml
D=Path(__file__).resolve().parent;ROOT=D.parents[2];sys.path.insert(0,str(ROOT))
from llm_object_classifier.box_segmentation import digest,label_key
from llm_object_classifier.grounding_common import freeze
from llm_object_classifier.localization_reverse import Experiment,CAMERAS
from llm_object_classifier.localization_pilot import transform_tree,pose_table,project_scan

def read(p):return json.loads(Path(p).read_text())
def write(p,v):Path(p).parent.mkdir(parents=True,exist_ok=True);Path(p).write_text(json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def csvwrite(p,rows):
    with Path(p).open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)

CATEGORIES={'chair':'chairs?','table':'tables?|desks?','box':'(?:cardboard )?boxes|(?:cardboard )?box','sofa':'sofas?|couch(?:es)?','cabinet':'cabinets?|cupboards?','shelf':'shelf|shelves','bag':'bags?|backpacks?','bin':'bins?|trash cans?','cart':'carts?|trolleys?|trolley','plant':'plants?','bottle':'bottles?','monitor':'monitors?|screens?','computer':'computers?','stool':'stools?','bench':'benches|bench'}
def canonical(label):
    text=label_key(label);matches=[]
    for name,pattern in CATEGORIES.items():
        m=re.search(r'\b(?:'+pattern+r')\b',text)
        if m:matches.append((m.start(),name))
    return min(matches)[1] if matches else text

def config():
    return dict(map_source='results/21.11.26/02_tracking/maps/tracked',baseline='results/21.11.26/02_tracking/localization/tracked',
        roi=[5.,-10.8,13.8,-5.],mapping='lt_changes_0',query='static_0',
        object_geometry=dict(min_sam_score=.8,min_cluster_hits=3,adjacent_range_gap_m=.15,max_cluster_range_span_m=.4,max_cluster_world_radius_m=.5,merge_radius_m=.6,minimum_localized_frames=3,min_time_span_s=.5,maximum_center_spread_m=.8),
        labels='pure stored source labels only; fixed+movable conflict => uncertain; >=3 votes of one class needed; uncertain evidence counted explicitly',
        online=dict(camera='camera_front',period_s=1.,maximum_classes=3,maximum_object_distance_m=8.,camera_half_angle_deg=70.,maximum_source_pose_age_s=.2,maximum_mask_age_s=.6,minimum_sam_score=.85,minimum_mask_pixels=80,maximum_mask_fraction=.8,depth_policy='no registered local RGB-D => keep every candidate; do not substitute LiDAR clusters',selection='last estimated confident pose strictly preceding image timestamp, propagated with wheel odometry; class prior only, no box/position restriction in fresh image',source_pose_exclusion=['GT','coverage','room membership','success','pose errors']),
        matcher=read(ROOT/'configs/lilocbench-scan-to-map.json'),tracking=read(ROOT/'configs/lilocbench-tracking.json'),confirmation=read(ROOT/'configs/lilocbench-relocalization.json')['confirmation'],
        success=dict(position_m=.1,yaw_deg=4.,room_reference_poses=478),seed=42,
        input_sha256={p:digest(ROOT/p) for p in ['data/lilocbench-filtered-map/static_0/raw.npz','data/lilocbench-filtered-map/lt_changes_0/raw.npz','data/lilocbench-reverse/projection.npz','docs/lilocbench-relocalization/scan-coverage.csv','maintenance/run_confirmed_relocalization.py','maintenance/run_sequential_scan_to_map.py','llm_object_classifier/localization_pilot.py']})

@lru_cache(maxsize=8)
def report(path):return {f['frame_id']:f for f in read(path)['frames']}

def cluster_hits(ranges,selected):
    groups=[];group=[]
    for i in np.flatnonzero(selected):
        if group and (i-group[-1]>1 or abs(float(ranges[i]-ranges[group[-1]]))>.15):
            if len(group)>=3 and np.ptp(ranges[group])<=.4:groups.append(group)
            group=[]
        group.append(int(i))
    if len(group)>=3 and np.ptp(ranges[group])<=.4:groups.append(group)
    return min(groups,key=lambda g:float(np.median(ranges[g]))) if groups else []

def build():
    assert not (D/'objects.json').exists(),'Object map already built'
    cfg=config();freeze(D/'protocol.json',cfg);start=time.perf_counter();e=Experiment(ROOT/'configs/lilocbench-reverse.json');a=e.arrays('lt_changes_0');laser=e.laser('lt_changes_0');cloud=e.cloud('lt_changes_0');world=np.full((a['ranges'].size,2),np.nan,np.float32);world[cloud['ids']]=cloud['points'];world=world.reshape(*a['ranges'].shape,2)
    cached=np.load(e.cache/'projection.npz');association=cached['association'];tree=transform_tree(yaml.safe_load((e.data/'lt_changes_0/transformations.yaml').read_text()));ot,op,_=pose_table(e.data/'lt_changes_0/dingo_velocity_controller/odom.txt');base_scan=tree('base_link','scan_front_link');objects=[];buckets={};observations=[];unknown={};mask_hashes={};status_hashes={};projection_checks=0
    for ci,camera in enumerate(CAMERAS):
        status_path=e.cache/f'{camera}-status-full.json';status_hashes[camera]=digest(status_path);statuses=read(status_path);intr=yaml.safe_load((e.data/'lt_changes_0'/camera/'color/intrinsics.yaml').read_text());ext=tree('base_link',camera+'_color_optical_frame')
        linked={}
        for i,t in enumerate(association[:,ci]):
            if np.isfinite(t):linked.setdefault(float(t),[]).append(i)
        for n,row in enumerate(statuses):
            if not row.get('mask_report'):continue
            frame=report(row['mask_report']).get(row['frame_id'])
            if frame is None:continue
            choices=linked.get(row['timestamp'],[]);i=min(choices,key=lambda j:abs(a['times'][j]+laser['scan_time']/2-row['timestamp'])) if choices else None
            uv=visible=None
            if i is not None:
                uv,visible=project_scan(a['ranges'][i],a['times'][i],row['timestamp'],laser,base_scan,ext,intr,ot,op,e.pilot['pose_max_gap']);assert np.array_equal(visible,cached['visible'][ci,i]);projection_checks+=1
                px=np.floor(uv[visible]).astype(int)
            for region in frame['regions']:
                name=canonical(region['label']);labels=[s['llm']['models'].get(e.pilot['classification_model'],{}).get('classification','uncertain') for s in region['sources']];label=labels[0] if labels and labels[0] in ['fixed','movable'] and all(x==labels[0] for x in labels) else 'uncertain';mixed='fixed' in labels and 'movable' in labels
                path=Path(row['mask_report']).parent/region['mask_path'];h=digest(path);assert h==region['mask_sha256'];mask_hashes[str(path.relative_to(ROOT))]=h;mask=np.asarray(Image.open(path))>0;assert mask.shape==(frame['image_size'][1],frame['image_size'][0]);center=None;position_reason='no_time_matched_cached_projection';support=[]
                if visible is not None:
                    selected=np.zeros(len(visible),bool);selected[visible]=mask[px[:,1],px[:,0]];selected&=np.isfinite(world[i]).all(axis=1);group=cluster_hits(a['ranges'][i],selected)
                    position_reason='insufficient_or_disconnected_lidar_support'
                    if group and region.get('sam_score',0)>=.8:
                        points=world[i,group];candidate=np.median(points,axis=0)
                        if np.max(np.linalg.norm(points-candidate,axis=1))<=.5:center=candidate;support=group;position_reason='calibrated_mask_lidar_cluster'
                observation=dict(camera=camera,frame_id=row['frame_id'],timestamp=float(row['timestamp']),region_id=region['region_id'],name=name,original_name=region['label'],label=label,source_label_conflict=mixed,scan_index=i,localized=center is not None,position_reason=position_reason,lidar_support_hits=len(support),x=float(center[0]) if center is not None else None,y=float(center[1]) if center is not None else None)
                obj=None
                if center is not None:
                    possible=[o for o in buckets.get(name,[]) if np.linalg.norm(center-np.asarray(o['_anchor']))<=.6]
                    if possible:obj=min(possible,key=lambda o:np.linalg.norm(center-np.asarray(o['_anchor'])))
                else:obj=unknown.get(name)
                if obj is None:
                    obj=dict(id=f'obj-{len(objects)+1:05d}',name=name,aliases=set(),label_counts=dict(fixed=0,movable=0,uncertain=0),observations=0,localized_observations=0,cameras=set(),source_conflict_count=0,_centers=[],_times=set(),_anchor=center.tolist() if center is not None else None)
                    objects.append(obj)
                    if center is not None:buckets.setdefault(name,[]).append(obj)
                    else:unknown[name]=obj
                obj['aliases'].add(region['label']);obj['label_counts'][label]+=1;obj['observations']+=1;obj['cameras'].add(camera);obj['source_conflict_count']+=int(mixed)
                if center is not None:obj['_centers'].append(center.tolist());obj['_times'].add(float(row['timestamp']));obj['localized_observations']+=1
                observation['object_id']=obj['id'];observations.append(observation)
            if n%400==0:print('objects',camera,n,'/',len(statuses),'hypotheses',len(objects),flush=True)
    for o in objects:
        counts=o['label_counts'];conflict=bool((counts['fixed'] and counts['movable']) or o['source_conflict_count']);o['label_conflict']=conflict;o['label']='uncertain' if conflict else 'movable' if counts['movable']>=3 else 'fixed' if counts['fixed']>=3 else 'uncertain';o['uncertain_observations']=counts['uncertain'];o['aliases']=sorted(o['aliases']);o['cameras']=sorted(o['cameras']);pts=np.asarray(o.pop('_centers'));times=sorted(o.pop('_times'));o.pop('_anchor')
        reliable=len(times)>=3 and times[-1]-times[0]>=.5
        if len(pts):
            center=np.median(pts,axis=0);spread=float(np.max(np.linalg.norm(pts-center,axis=1)));reliable=bool(reliable and spread<=.8);o['position']=dict(x=float(center[0]),y=float(center[1]),area_xyxy=[float(pts[:,0].min()),float(pts[:,1].min()),float(pts[:,0].max()),float(pts[:,1].max())],center_spread_m=spread,reliable=reliable,kind='observed_surface_cluster',distinct_frame_timestamps=len(times))
        else:o['position']=None;reliable=False
        o['position_reliable']=reliable;o['position_uncertainty_reason']=None if reliable else 'no calibrated support or <3 independent frame timestamps over >=0.5s';o['physical_identity_verified']=False
    value=dict(schema='lilocbench-object-map-v1',coordinate_frame='map; same official mapping frame as occupancy grid',source_sequence='lt_changes_0',cameras=list(CAMERAS),map_sha256=digest(ROOT/cfg['map_source']/'occupancy.npy'),merge_policy='same canonical object type within 0.6 m of fixed seed; label votes retained, fixed/movable conflicts become uncertain; unsupported detections pooled per name without claimed physical identity',objects=objects)
    write(D/'objects.json',value);csvwrite(D/'mapping-observations.csv',observations);write(D/'mapping-mask-hashes.json',mask_hashes);write(D/'build-audit.json',dict(wall_s=time.perf_counter()-start,status_sha256=status_hashes,masks_verified=len(mask_hashes),observations=len(observations),object_hypotheses=len(objects),reliable_positions=sum(o['position_reliable'] for o in objects),reliable_movable=sum(o['position_reliable'] and o['label']=='movable' for o in objects),label_conflicts=sum(o['label_conflict'] for o in objects),cached_projection_visibilities_verified=projection_checks,new_model_calls=0));plot_objects(objects,cfg)

def plot_objects(objects,cfg):
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    grid=np.load(ROOT/cfg['map_source']/'occupancy.npy');fig,axes=plt.subplots(1,2,figsize=(16,7))
    for ax,bounds in zip(axes,[[-13,-14,18,15],cfg['roi']]):
        ax.imshow(np.where(grid==100,0,np.where(grid==0,1,.7)),origin='lower',extent=[-25,25,-25,25],cmap='gray',vmin=0,vmax=1)
        for label,color in [('fixed','royalblue'),('movable','orangered'),('uncertain','purple')]:
            os=[o for o in objects if o['position_reliable'] and o['label']==label];ax.scatter([o['position']['x'] for o in os],[o['position']['y'] for o in os],s=10,c=color,label=label,alpha=.65)
        if ax==axes[1]:
            for o in objects:
                if o['position_reliable'] and o['label']=='movable':
                    x=o['position']['x'];y=o['position']['y']
                    if bounds[0]<=x<=bounds[2] and bounds[1]<=y<=bounds[3]:ax.text(x,y,o['id'][4:],fontsize=5)
        ax.set(xlim=(bounds[0],bounds[2]),ylim=(bounds[1],bounds[3]),aspect='equal',xlabel='x [m]',ylabel='y [m]');ax.legend()
    fig.tight_layout();fig.savefig(D/'map-objects.png',dpi=160);plt.close(fig)

if __name__=='__main__':build()
