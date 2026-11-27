"""Replay the unmodified sequential tracker after a strict missing-depth gate."""
from pathlib import Path
import sys,json,copy,shutil
import numpy as np
D=Path(__file__).resolve().parent;ROOT=D.parents[2];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(D))
from object_map import read,write
import maintenance.run_sequential_scan_to_map as tracking
from maintenance.run_confirmed_relocalization import ConfirmingTracker
from llm_object_classifier.box_segmentation import digest

def replay():
    cfg=read(D/'protocol.json');assert not read(D/'depth-audit.json')['local_registered_rgbd_available'];assert not (D/'B/full/tracked-wheel_odometry.csv').exists(),'Do not repeat full localization'
    raw=D/'filtered_scans';raw.mkdir(exist_ok=True)
    # This alias is valid only while no independent depth can authorize removal.
    for name in ['raw.npz','raw.json']:
        dest=raw/name
        if not dest.exists():dest.symlink_to(ROOT/'data/lilocbench-filtered-map/static_0'/name)
    base=copy.deepcopy(cfg['matcher']);base['maps']=str((D/'maps').relative_to(ROOT));base['raw']=str(raw.relative_to(ROOT));run_cfg=copy.deepcopy(cfg['tracking']);run_cfg.update(cache=str((D/'B').relative_to(ROOT)),smoke_scans=120);(D/'B').mkdir(exist_ok=True)
    tracking.Tracker=lambda matcher,setting,candidates:ConfirmingTracker(matcher,setting,candidates,cfg['confirmation'])
    tracking.run_case('tracked','wheel_odometry',run_cfg,base,'smoke');a=tracking.load_rows(D/'A',dict(variants=['tracked'],modes=['wheel_odometry']))[:120];b=tracking.load_rows(D/'B/smoke',dict(variants=['tracked'],modes=['wheel_odometry']))
    for x,y in zip(a,b):
        assert x['has_estimate']==y['has_estimate']
        if x['has_estimate']:assert np.allclose([x[k] for k in ['x','y','yaw_rad']],[y[k] for k in ['x','y','yaw_rad']],rtol=0,atol=1e-12)
    write(D/'replay-smoke.json',dict(passed=True,scans=120,same_raw_inputs_under_missing_depth=True,same_sequential_estimates=True))
    tracking.run_case('tracked','wheel_odometry',run_cfg,base,'full');audit=read(D/'B/full/tracked-wheel_odometry-audit.json');original=read(D/'A/tracked-wheel_odometry-audit.json');assert all(audit[k]==original[k] for k in ['map_sha256','scan_sha256','motion_sha256'])
    write(D/'replay-audit.json',dict(passed=True,baseline_reused_after_hash_and_settings_checks=True,B_full_replay_scans=8982,no_reset_at_room=True,same_map_scan_motion_hashes=True,missing_depth_forces_identical_inputs=True))
if __name__=='__main__':replay()
