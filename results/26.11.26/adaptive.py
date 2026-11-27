"""SE(2) LiDAR/odometry blending; map-side fixed-object consistency, no GT."""
from pathlib import Path
import sys
import numpy as np
from scipy.spatial import cKDTree
D=Path(__file__).resolve().parent;ROOT=D.parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(D))
from common import read
from maintenance.run_confirmed_relocalization import ConfirmingTracker
from maintenance.run_sequential_scan_to_map import move
from maintenance.run_reverse_short import wrap
from llm_object_classifier.localization_pilot import pose_table,interpolate

class FixedEvidence:
    def __init__(self,objects_path,frames_path=None):
        cfg=read(D/'protocol.json');self.cfg=cfg['controller'];self.frames=read(frames_path or D/'query/front_1hz/fixed-observations.json');self.available=np.array([r['available_at'] for r in self.frames]);order=np.argsort(self.available);self.frames=[self.frames[i] for i in order];self.available=self.available[order];ot,op,_=pose_table(ROOT/'data/lilocbench-pilot/static_0/dingo_velocity_controller/odom.txt');image_odom,valid=interpolate(ot,op,[f['timestamp'] for f in self.frames],.15)
        for f,od,good in zip(self.frames,image_odom,valid):f['odom']=od;f['odom_valid']=bool(good)
        objects=read(objects_path)['objects'];self.index={}
        for cls in cfg['fixed_observations']['classes']:
            items=[o for o in objects if o['class']==cls and o['permanence']=='fixed' and o['position_reliable'] and not o['label_conflict']];xy=np.array([[o['position']['x'],o['position']['y']] for o in items])
            if len(xy):self.index[cls]=(items,xy,cKDTree(xy))
    def score(self,t,pose,odom,start):
        i=int(np.searchsorted(self.available,t,side='right')-1)
        if i<0:return 0,False,None,None
        f=self.frames[i]
        if f['timestamp']<start or t-f['timestamp']>self.cfg['observation_maximum_age_s'] or not f['odom_valid']:return 0,False,None,f['timestamp']
        source=f['odom'];cs=np.cos(source[2]);ss=np.sin(source[2]);cc=np.cos(odom[2]);sc=np.sin(odom[2]);cp=np.cos(pose[2]);sp=np.sin(pose[2]);matches=[]
        for o in f['objects']:
            if o['class'] not in self.index:continue
            x,y=o['local_xy'];wx=source[0]+cs*x-ss*y-odom[0];wy=source[1]+ss*x+cs*y-odom[1];bx=cc*wx+sc*wy;by=-sc*wx+cc*wy;point=np.array([pose[0]+cp*bx-sp*by,pose[1]+sp*bx+cp*by]);items,xy,tree=self.index[o['class']];dist,ix=tree.query(point,k=2 if len(items)>1 else 1)
            best=float(np.atleast_1d(dist)[0]);idx=int(np.atleast_1d(ix)[0]);gap=float(np.atleast_1d(dist)[1]-best) if len(items)>1 else np.inf
            if best<=self.cfg['semantic_tolerance_m'] and gap>=self.cfg['semantic_distinct_margin_m']:matches.append((best,items[idx]['id'],np.array([bx,by])))
        unique=[];used=set()
        for m in sorted(matches,key=lambda m:m[0]):
            if m[1] not in used:unique.append(m);used.add(m[1])
        separated=any(np.linalg.norm(a[2]-b[2])>=self.cfg['semantic_pair_separation_m'] for n,a in enumerate(unique) for b in unique[n+1:]);median=float(np.median([m[0] for m in unique])) if unique else None
        strong=bool(len(unique)>=self.cfg['semantic_minimum_objects'] and separated and median<=self.cfg['semantic_median_tolerance_m']);return len(unique),strong,median,f['timestamp']

class AdaptiveTracker(ConfirmingTracker):
    def __init__(self,matcher,tracking_cfg,candidates,confirmation,controller,evidence=None,start_time=-np.inf,bonus=False):
        super().__init__(matcher,tracking_cfg,candidates,confirmation);self.bonus=bonus;self.controller=controller;self.evidence=evidence;self.streak=0;self.streak_start=None;self.start_time=start_time;self.current_odom=None
    def step(self,t,pts,motion):
        previous=None if self.pose is None else self.pose.copy();predicted=move(previous,motion) if previous is not None else None;result=super().step(t,pts,motion);raw=result['pose'];c=self.controller
        n=max(1,len(pts));score=result['score'];margin=result['margin'];matched=result['matched'] or 0;unknown=result['unknown'] or 0
        lidar_strong=bool(score is not None and margin is not None and score>=c['strong_score'] and margin>=c['strong_margin'] and matched/n>=c['strong_match_fraction'] and (n-unknown)/n>=c['strong_known_fraction'])
        semantic_count=0;semantic_strong=self.evidence is None;residual=None;source_time=None
        support=raw
        if self.pending is not None:support=self.pending['odometry_pose']
        if self.evidence is not None and support is not None:semantic_count,semantic_strong,residual,source_time=self.evidence.score(t,np.asarray(support),self.current_odom,self.start_time)
        strong=bool(lidar_strong) if self.bonus else bool(lidar_strong and semantic_strong)
        if strong:
            if self.streak==0:self.streak_start=t
            self.streak+=1
        else:self.streak=0;self.streak_start=None
        confirmed=bool(self.streak>=c['consecutive_strong'] and t-self.streak_start>=c['minimum_strong_span_s']);weight=c['strong_lidar_weight'] if confirmed else c['weak_lidar_weight']
        lidar_update=result['match_accepted']
        if self.bonus and not confirmed and lidar_update and lidar_strong and semantic_strong:weight=c['bonus_lidar_weight']
        if raw is None:weight=0.
        elif predicted is None:
            # Unknown start: a LiDAR proposal establishes a frame only after the
            # unchanged global confirmation. No wheel-origin-to-map pose exists.
            self.pose=np.asarray(raw);weight=1.
        elif lidar_update:
            innovation=np.asarray(raw)-predicted;innovation[2]=wrap(innovation[2]);self.pose=predicted+weight*innovation;self.pose[2]=wrap(self.pose[2])
        else:self.pose=predicted;weight=0.
        self.uncertain=bool(self.pose is None or not confirmed or not lidar_update or result['pending'])
        result.update(pose=None if self.pose is None else self.pose.copy(),uncertain=self.uncertain,lidar_weight=weight,odometry_weight=1-weight,lidar_strong=lidar_strong,semantic_matches=semantic_count,semantic_strong=semantic_strong,semantic_residual_m=residual,semantic_source_timestamp=source_time,strong_streak=self.streak,known_area=bool(confirmed and lidar_update and not result['pending']))
        return result
