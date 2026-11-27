"""Frozen experiment definitions; no query ground truth enters algorithms."""
from pathlib import Path
import csv,json,sys
import numpy as np
D=Path(__file__).resolve().parent;ROOT=D.parents[1];sys.path.insert(0,str(ROOT))
from llm_object_classifier.box_segmentation import digest
MAPS=['original','front','three','tracked','empty'];METHODS=['baseline','adaptive_lidar','adaptive_objects']
def read(p):return json.loads(Path(p).read_text())
def write(p,v):Path(p).parent.mkdir(parents=True,exist_ok=True);Path(p).write_text(json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def csvwrite(p,rows):
    with Path(p).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def freeze():
    from llm_object_classifier.grounding_common import freeze as immutable
    raw=np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz');t=raw['times'];eligible=np.flatnonzero(t<=t[-1]-30);starts=np.sort(np.random.default_rng(42).choice(eligible,10,replace=False)).tolist()
    cfg=dict(maps=MAPS,methods=METHODS,seed=42,global_start_indices=starts,global_horizon_s=30.,global_stable_correct_s=1.,global_selection='uniform scan indices without replacement using times only; no GT or coverage used to select starts',workers=4,
      controller=dict(strong_score=.35,strong_match_fraction=.5,strong_known_fraction=.7,strong_margin=.03,consecutive_strong=5,minimum_strong_span_s=.2,weak_lidar_weight=.1,strong_lidar_weight=.8,semantic_minimum_objects=2,semantic_tolerance_m=.5,semantic_median_tolerance_m=.35,semantic_distinct_margin_m=.1,semantic_pair_separation_m=.75,observation_maximum_age_s=1.5),
      fixed_observations=dict(classes=['door','window','radiator','cabinet'],sam_minimum_score=.85,minimum_mask_pixels=80,minimum_cluster_hits=3,adjacent_range_gap_m=.15,maximum_range_span_m=.4,maximum_cluster_radius_m=.5,camera='camera_front',source='cached full native Florence <OD> output at approximately 1 Hz; fresh SAM only for fixed regions'),
      map_objects=dict(source='results/21.11.26/04_object_map_localization/mapping-observations.csv',merge_radius_m=.6,minimum_times=3,minimum_span_s=.5,maximum_spread_m=.8,conflict='fixed+movable or original mixed source labels => uncertain'),
      matcher=read(ROOT/'configs/lilocbench-scan-to-map.json'),tracking=read(ROOT/'configs/lilocbench-tracking.json'),confirmation=read(ROOT/'configs/lilocbench-relocalization.json')['confirmation'],
      success=dict(position_m=.1,yaw_deg=4.,color_error_cm=[0,30],coverage='exact existing scan-coverage.csv; 7550 whole, 478 room'),
      hashes={p:digest(ROOT/p) for p in ['data/lilocbench-filtered-map/static_0/raw.npz','data/lilocbench-filtered-map/lt_changes_0/raw.npz','docs/lilocbench-relocalization/scan-coverage.csv','results/21.11.26/04_object_map_localization/mapping-observations.csv','maintenance/run_confirmed_relocalization.py','maintenance/run_sequential_scan_to_map.py']})
    immutable(D/'protocol.json',cfg);return cfg

def object_class(label):
    import re
    low=label.lower()
    if 'handle' in low:return 'door_handle' if 'door' in low else low
    for name,pattern in [('door',r'\bdoors?\b'),('window',r'\bwindows?\b'),('wall',r'\bwalls?\b'),('floor',r'\bfloor|tiles\b'),('radiator',r'\bradiators?\b'),('staircase',r'\bstaircase|stairs\b')]:
        if re.search(pattern,low):return name
    return low
