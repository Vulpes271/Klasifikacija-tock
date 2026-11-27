"""Validate serialized pilot evidence without inference or localization replay."""
from pathlib import Path
import csv,json,hashlib,re
from collections import Counter
import numpy as np
D=Path(__file__).resolve().parent;ROOT=D.parents[2]
def read(p):return json.loads(Path(p).read_text())
def table(p):return list(csv.DictReader(Path(p).open()))
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def validate():
    objects=read(D/'objects.json')['objects'];ids={o['id'] for o in objects};assert len(ids)==len(objects)
    observations=table(D/'mapping-observations.csv');counts=Counter(r['object_id'] for r in observations);labels=Counter((r['object_id'],r['label']) for r in observations)
    assert sum(o['observations'] for o in objects)==len(observations)==69587
    for o in objects:
        assert o['observations']==counts[o['id']]
        assert all(o['label_counts'][k]==labels[(o['id'],k)] for k in ['fixed','movable','uncertain'])
        if o['label_conflict']:assert o['label']=='uncertain'
        if o['position_reliable']:
            p=o['position'];assert p and p['reliable'] and p['distinct_frame_timestamps']>=3 and p['center_spread_m']<=.8
    frames=read(D/'image-plan.json');detections=[read(p) for p in sorted((D/'detections').glob('*.json'))];assert len(frames)==len(detections)==599
    allowed=read(D/'selection-audit.json')['source_pose_fields'];assert not any(any(k in f for k in ['gt','success','covered','room','error']) for f in allowed)
    for r in detections:
        if r['source_pose_timestamp'] is not None:assert r['source_pose_timestamp']<r['timestamp']
        if 'available_at' in r:assert abs(r['available_at']-r['timestamp']-r['image_to_mask_s'])<1e-6
    audit=table(D/'scan-filtering.csv');assert len(audit)==8982
    for r in audit:
        assert int(r['removed_hits'])==0 and r['filter_used']=='False' and r['raw_fallback']=='True'
        if r['mask_available_at']:assert float(r['mask_available_at'])<=float(r['timestamp'])
    allrows={k:table(D/f'{k}-poses.csv') for k in ['A','B']};stats=read(D/'localization.json')
    for x,y in zip(allrows['A'],allrows['B']):
        for key in ['scan_index','timestamp','x','y','yaw_rad','uncertain','pending']:assert x[key]==y[key]
    for name,rows in allrows.items():
        selected=[r for r in rows if r['included_room']=='True'];assert len(selected)==478
        stat=next(s for s in stats if s['variant']==name);assert stat['n']==sum(r['success']=='True' for r in selected)
        available=[r for r in selected if r['has_estimate']=='True'];assert stat['missing']==478-len(available)
        for error,prefix in [('position_error_cm','position_cm'),('yaw_error_deg','yaw_deg')]:
            values=np.array([float(r[error]) for r in available]);assert np.isclose(np.sqrt(np.mean(values**2)),stat['rmse_'+prefix]);assert np.isclose(np.percentile(values,95),stat['p95_'+prefix])
    assert sha(D/'maps/tracked/occupancy.npy')==sha(ROOT/'results/21.11.26/02_tracking/maps/tracked/occupancy.npy')
    assert (D/'maps/tracked/objects.json').resolve()==D/'objects.json'
    for link in re.findall(r'\]\(([^)]+)\)',(D/'README.md').read_text()):assert (D/link).exists(),link
    print(json.dumps(dict(passed=True,serialized_object_observations=len(observations),unique_object_hypotheses=len(ids),causal_image_slots=599,full_sequence_scans=8982,same_room_references=478,no_removed_rays_without_rgbd=True,all_csv_metrics_recomputed=True),indent=2))
if __name__=='__main__':validate()
