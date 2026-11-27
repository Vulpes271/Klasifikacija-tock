"""Frozen front-primary Gemma map repair, using existing inference only."""
from pathlib import Path
import sys,json,csv,hashlib,time
import numpy as np
D=Path(__file__).resolve().parent;P=D.parent;ROOT=P.parents[1];sys.path.insert(0,str(P));sys.path.insert(0,str(ROOT))
from common import read,write,csvwrite,digest,object_class
from gemma_build import experiment
from llm_object_classifier.localization_reverse import CAMERAS
from llm_object_classifier.localization_pilot import transform_tree,pose_table,interpolate,project_scan
sys.path.insert(0,str(ROOT/'results/21.11.26/04_object_map_localization'))
from object_map import cluster_hits
import yaml
from functools import lru_cache
@lru_cache(maxsize=8)
def report(path):return {f['frame_id']:f for f in read(path)['frames']}
@lru_cache(maxsize=128)
def mask(path):
 from PIL import Image
 return np.asarray(Image.open(path))>0

def freeze():
 cfg=read(P/'protocol.json');cfg['front_primary']=dict(sam_score=.85,min_pixels=80,min_cluster_hits=3,range_gap_m=.15,range_span_m=.4,cluster_radius_m=.5,merge_radius_m=.6,association_margin_m=.15,repeat_position_m=.3,repeat_time_s=.5,front_surface_radius_m=.15,object_point_radius_m=.8,registered_rgbd=False,depth_fallback='two reliable REAL detections of the same class and spatial object from wheel positions >=0.3m apart, timestamps >=0.5s apart; propagation never confirms; only observations at/after confirmation remove side-only points',front_policy='existing front-camera removals are primary; reliable front fixed support globally vetoes removals on the same/spatially connected surface or object; valid front-fixed identity persists across tracking clips',side_policy='add only existing three-camera side-only removals supported by a reliable foreground mask cluster and causal repeat confirmation; keep unconfirmed points',tracking=dict(model='SAM 2.1 Hiera Small VideoPredictor',max_segment_s=.6,min_adjacent_iou=.25,min_area_ratio=.5,max_area_ratio=2.,independent_votes=0),source_commit='7306a9cda0a7228ff8455d90d72b2400ef8e52a9');cfg['diagnostic']=dict(first_failure_method='Gemma three/adaptive_lidar',corridor='evaluation-mask.csv: included AND visited_region=corridor',position_failure_m=1.,query_offsets_s=[-2.,-1.,-.2,0.,.2,1.],mapping_pairs='nearest LT robot pose with valid three-camera association; GT used only to select/annotate diagnostic pairs, never filter rules');cfg['hashes']['evaluation_mask_6748']=digest(P/'evaluation-mask.csv');cfg['hashes']['gemma_projection']=digest(P/'cache/gemma/projection.npz');cfg['hashes']['gemma_labels']=digest(P/'cache/gemma/labels.json');path=D/'protocol.json'
 if path.exists():assert read(path)==cfg
 else:write(path,cfg)
 return cfg
class Projection:
 def __init__(self):
  self.e=experiment();self.a=self.e.arrays('lt_changes_0');self.laser=self.e.laser('lt_changes_0');cloud=self.e.cloud('lt_changes_0');self.world=np.full((self.a['ranges'].size,2),np.nan,np.float32);self.world[cloud['ids']]=cloud['points'];self.world=self.world.reshape(*self.a['ranges'].shape,2);self.ids=cloud['ids'];self.points=cloud['points'];self.saved=dict(np.load(P/'cache/gemma/projection.npz'));folder=self.e.data/'lt_changes_0';self.tree=transform_tree(yaml.safe_load((folder/'transformations.yaml').read_text()));self.ot,self.op,_=pose_table(folder/'dingo_velocity_controller/odom.txt');self.base=self.tree('base_link','scan_front_link');self.geometry={c:(self.tree('base_link',c+'_color_optical_frame'),yaml.safe_load((folder/c/'color/intrinsics.yaml').read_text())) for c in CAMERAS};self.statuses={c:read(P/'cache/gemma'/f'{c}-status-full.json') for c in CAMERAS};self.lookup={c:{r['timestamp']:r for r in rows if r['classification_valid'] and r.get('mask_report')} for c,rows in self.statuses.items()}
 def uv(self,i,t,c):
  ext,intr=self.geometry[c];return project_scan(self.a['ranges'][i],self.a['times'][i],t,self.laser,self.base,ext,intr,self.ot,self.op,.15)
 def selected(self,i,uv,visible,path):
  hit=np.zeros(len(visible),bool);px=np.floor(uv[visible]).astype(int);hit[visible]=mask(path)[px[:,1],px[:,0]];hit&=np.isfinite(self.world[i]).all(axis=1);return hit

def confirmed_at(observations):
 real=sorted([r for r in observations if r.get('independent',True) and r['label']=='movable'],key=lambda r:r['timestamp'])
 for j,b in enumerate(real):
  if any(b['timestamp']-a['timestamp']>=.5 and np.linalg.norm(np.array(b['robot_xy'])-a['robot_xy'])>=.3 for a in real[:j]):return b['timestamp']
 return None

def allow_side(obj,t):return not obj['front_fixed'] and obj['confirmed_at'] is not None and t>=obj['confirmed_at']
