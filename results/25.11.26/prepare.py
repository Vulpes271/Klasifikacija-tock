"""Rebuild three-camera LiDAR grid and attach pooled three-camera object evidence."""
from pathlib import Path
import csv,json,sys,shutil,time
from collections import Counter
import numpy as np
D=Path(__file__).resolve().parent;ROOT=D.parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(D))
from common import *
from llm_object_classifier.localization_reverse import Experiment
from llm_object_classifier.box_segmentation import digest

def prepare():
    cfg=freeze();assert not (D/'map-build-audit.json').exists(),'Do not rebuild completed map';start=time.perf_counter();e=Experiment(ROOT/'configs/lilocbench-reverse.json');old=np.load(e.cache/'projection.npz')['removed'][1];e.cache=D/'cache/map-rays';e.cache.mkdir(parents=True,exist_ok=True);e.output=D;e.build_map('lt_changes_0',[old],['three']);assert np.array_equal(np.load(D/'maps/three/occupancy.npy'),np.load(ROOT/'results/lilocbench-reverse/maps/three/occupancy.npy'))
    for name in MAPS:
        if name=='three':continue
        source=ROOT/('results/21.11.26/02_tracking/maps/tracked' if name=='tracked' else f'results/lilocbench-reverse/maps/{name}');shutil.copytree(source,D/'maps'/name,dirs_exist_ok=True)
    observations=list(csv.DictReader((ROOT/cfg['map_objects']['source']).open()));groups=[];buckets={};unlocated={}
    for r in observations:
        cls=object_class(r['name']);localized=r['localized']=='True';center=np.array([float(r['x']),float(r['y'])]) if localized else None;chosen=None
        if localized:
            candidates=[g for g in buckets.get(cls,[]) if np.linalg.norm(center-g['_anchor'])<=.6]
            if candidates:chosen=min(candidates,key=lambda g:np.linalg.norm(center-g['_anchor']))
        else:chosen=unlocated.get(cls)
        if chosen is None:
            chosen=dict(id=f'obj-{len(groups)+1:05d}',**{'class':cls},observations=0,labels=Counter(),cameras=set(),aliases=set(),source_label_conflicts=0,_positions=[],_times=set(),_anchor=center);groups.append(chosen)
            if localized:buckets.setdefault(cls,[]).append(chosen)
            else:unlocated[cls]=chosen
        chosen['observations']+=1;chosen['labels'][r['label']]+=1;chosen['cameras'].add(r['camera']);chosen['aliases'].add(r['original_name']);chosen['source_label_conflicts']+=r['source_label_conflict']=='True'
        if localized:chosen['_positions'].append(center);chosen['_times'].add(float(r['timestamp']))
    for g in groups:
        hist=g['labels'];conflict=bool((hist['fixed'] and hist['movable']) or g['source_label_conflicts']);g['permanence']='uncertain' if conflict else 'fixed' if hist['fixed']>=3 else 'movable' if hist['movable']>=3 else 'uncertain';g['label_conflict']=conflict;g['labels']=dict(hist);g['cameras']=sorted(g['cameras']);g['aliases']=sorted(g['aliases']);positions=np.array(g.pop('_positions'));times=sorted(g.pop('_times'));g.pop('_anchor');reliable=False
        if len(positions):
            center=np.median(positions,axis=0);spread=float(np.linalg.norm(positions-center,axis=1).max());reliable=bool(len(times)>=3 and times[-1]-times[0]>=.5 and spread<=.8);g['position']=dict(x=float(center[0]),y=float(center[1]),bounds_xyxy=[float(positions[:,0].min()),float(positions[:,1].min()),float(positions[:,0].max()),float(positions[:,1].max())],spread_m=spread)
        else:g['position']=None
        g['position_reliable']=reliable;g['position_reliability']=dict(reliable=reliable,distinct_times=len(times),reason='calibrated mask-LiDAR surface support' if reliable else 'insufficient/spread/absent support');g['physical_identity_verified']=False
    value=dict(schema='lilocbench-spatial-objects-v2',source_sequence='lt_changes_0',cameras=['camera_front','camera_left','camera_right'],frame='map',merge='canonical class, fixed spatial seed radius 0.6 m; nonlocalized evidence pooled per class without instance claim',objects=groups)
    write(D/'objects.json',value)
    for name in MAPS:
        p=D/'maps'/name/'objects.json'
        if p.exists() or p.is_symlink():p.unlink()
        p.symlink_to('../../objects.json')
    audit=dict(three_grid_rebuilt_identically=True,scans=6540,observations=len(observations),object_hypotheses=len(groups),reliable_fixed=sum(g['permanence']=='fixed' and g['position_reliable'] for g in groups),conflicts=sum(g['label_conflict'] for g in groups),new_qwen_calls=0,map_sha256={n:digest(D/'maps'/n/'occupancy.npy') for n in MAPS},wall_s=time.perf_counter()-start);write(D/'map-build-audit.json',audit)
    # Existing AMCL runs are not ranked against unknown-start methods: they were GT initialized.
    amcl=[]
    for name in ['original','front','three','empty']:
        for seed in range(42,52):
            p=ROOT/f'results/lilocbench-reverse/runs/reverse-{name}/natural/seed-{seed}/standard/poses.json';amcl.append(dict(map=name,seed=seed,poses_present=p.exists(),comparable=False,reason='initial pose supplied from reference; new protocol forbids initial pose',source=str(p.relative_to(ROOT))))
    csvwrite(D/'amcl-compatibility.csv',amcl);write(D/'global-starts.json',[dict(episode=n,start_scan=i,start_timestamp=float(np.load(ROOT/cfg['matcher']['raw']/'raw.npz')['times'][i])) for n,i in enumerate(cfg['global_start_indices'])]);print(audit,flush=True)
if __name__=='__main__':prepare()
