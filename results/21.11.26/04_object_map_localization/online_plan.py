"""Causal object-type selection; GT columns never enter this module's state."""
from pathlib import Path
import csv,json,sys,shutil
import numpy as np
import yaml
D=Path(__file__).resolve().parent;ROOT=D.parents[2];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(D))
from object_map import read,write,csvwrite,CATEGORIES
from llm_object_classifier.box_segmentation import digest
from llm_object_classifier.localization_pilot import pose_table,interpolate,transform_tree
from maintenance.run_sequential_scan_to_map import move
from maintenance.run_reverse_short import wrap

def plan():
    cfg=read(D/'protocol.json');obj=read(D/'objects.json');source=ROOT/cfg['baseline'];audit=read(source/'tracked-wheel_odometry-audit.json')
    assert audit['map_sha256']==digest(ROOT/cfg['map_source']/'occupancy.npy');assert audit['scan_sha256']==cfg['input_sha256']['data/lilocbench-filtered-map/static_0/raw.npz']
    prior=read(ROOT/'docs/lilocbench-relocalization/protocol.json');assert prior['tracking']==cfg['tracking'] and prior['matcher']==cfg['matcher'];assert prior['source_sha256']==digest(ROOT/'maintenance/run_confirmed_relocalization.py');assert prior['tracking_source_sha256']==digest(ROOT/'maintenance/run_sequential_scan_to_map.py')
    # The whitelist deliberately strips GT, errors, success, room and coverage.
    allowed=['scan_index','timestamp','x','y','yaw_rad','has_estimate','uncertain','pending','match_accepted']
    states=[{k:r[k] for k in allowed} for r in csv.DictReader((source/'tracked-wheel_odometry.csv').open())]
    times=np.array([float(r['timestamp']) for r in states]);folder=ROOT/'data/lilocbench-pilot/static_0';ot,op,_=pose_table(folder/'dingo_velocity_controller/odom.txt');tree=transform_tree(yaml.safe_load((folder/'transformations.yaml').read_text()));ext=tree('base_link','camera_front_color_optical_frame');scan_z=tree('base_link','scan_front_link')[2,3];optical=np.linalg.inv(ext)
    objects=[o for o in obj['objects'] if o['label']=='movable' and o['position_reliable'] and o['name'] in CATEGORIES]
    frames=read(ROOT/'results/21.11.26/03_online_scan/plan.json');jobs=[]
    # Depth inventory is checked independently of reference/query poses.
    depths=[str(p.relative_to(ROOT)) for base in [ROOT/'data',ROOT/'results'] for p in base.rglob('depth') if p.is_dir() and 'static_0' in p.parts and any(p.rglob('*.png'))]
    assert not depths,'RGB-D is now present: register and audit before applying this frozen fallback'
    write(D/'depth-audit.json',dict(local_registered_rgbd_available=False,local_depth_image_folders=depths,new_downloads=0,policy='keep candidates; no inferred LiDAR-depth substitute'))
    for n,f in enumerate(frames):
        t=f['timestamp'];j=int(np.searchsorted(times,t,side='left')-1);classes=[];near=[];pose=None;reason='no_preceding_pose';source_index=None
        if j>=0:
            r=states[j];source_index=int(r['scan_index']);age=t-float(r['timestamp']);good=r['has_estimate']=='True' and r['uncertain']=='False' and r['pending']=='False' and r['match_accepted']=='True' and age<=.2
            reason='pose_uncertain_or_old'
            if good:
                od,valid=interpolate(ot,op,[float(r['timestamp']),t],.15)
                if valid.all():
                    dx,dy=od[1,:2]-od[0,:2];yaw=od[0,2];delta=np.array([np.cos(yaw)*dx+np.sin(yaw)*dy,-np.sin(yaw)*dx+np.cos(yaw)*dy,wrap(od[1,2]-yaw)]);pose=move(np.array([float(r[k]) for k in ['x','y','yaw_rad']]),delta);c=np.cos(pose[2]);s=np.sin(pose[2]);types={}
                    for o in objects:
                        pos=o['position'];dx=pos['x']-pose[0];dy=pos['y']-pose[1];distance=float(np.hypot(dx,dy));p=optical@np.array([c*dx+s*dy,-s*dx+c*dy,scan_z,1.]);angle=float(abs(np.degrees(np.arctan2(p[0],p[2]))))
                        if distance<=8 and p[2]>0 and angle<=70:
                            near.append(dict(id=o['id'],name=o['name'],distance_m=distance));types[o['name']]=min(types.get(o['name'],np.inf),distance)
                    classes=[k for k,v in sorted(types.items(),key=lambda x:(x[1],x[0]))[:3]];reason='scheduled' if classes else 'no_reliable_nearby_movable_types'
                else:reason='odometry_gap'
        assert source_index is None or times[j]<t
        path=Path(f['path']);assert path.exists();h=digest(path)
        if f.get('image_sha256'):assert h==f['image_sha256']
        jobs.append(dict(job=n,path=str(path),image_sha256=h,timestamp=t,source_pose_scan_index=source_index,source_pose_timestamp=float(times[j]) if j>=0 else None,estimated_pose=pose.tolist() if pose is not None else None,classes=classes,nearby_objects=near,reason=reason))
    write(D/'image-plan.json',jobs);write(D/'selection-audit.json',dict(image_slots=len(jobs),scheduled=sum(j['reason']=='scheduled' for j in jobs),source_pose_fields=allowed,uses_query_gt=False,source_estimates='causal raw A estimates; valid for B because absent RGB-D forces identical raw inputs; full B replay will verify identity',objects_sha256=digest(D/'objects.json'),baseline_csv_sha256=digest(source/'tracked-wheel_odometry.csv')))
    dest=D/'maps/tracked';shutil.copytree(ROOT/cfg['map_source'],dest,dirs_exist_ok=True);link=dest/'objects.json'
    if not link.exists():link.symlink_to('../../objects.json')
    out=D/'A';out.mkdir(exist_ok=True)
    for f in ['tracked-wheel_odometry.csv','tracked-wheel_odometry-audit.json']:shutil.copyfile(source/f,out/f)
    print('image plan',len(jobs),'scheduled',sum(bool(j['classes']) for j in jobs),flush=True)
if __name__=='__main__':plan()
