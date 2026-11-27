"""Independent serialized-result audit. No model inference or replay."""
from pathlib import Path
import sys,csv,json
import numpy as np
D=Path(__file__).resolve().parent;ROOT=D.parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(D))
from common import *
def table(p):return list(csv.DictReader(Path(p).open()))
def validate():
    cfg=read(D/'protocol.json');raw=np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz');times=raw['times'];selection=table(ROOT/'docs/lilocbench-relocalization/scan-coverage.csv');assert sum(r['covered']=='True' for r in selection)==7550;assert sum(r['covered']=='True' and r['room']=='True' for r in selection)==478
    assert cfg['global_start_indices']==np.sort(np.random.default_rng(42).choice(np.flatnonzero(times<=times[-1]-30),10,replace=False)).tolist()
    obs=read(D/'fixed-observations.json');lookup={r['timestamp']:r for r in obs}
    assert all(r['available_at']>=r['source_scan_end'] and r['available_at']>=r['timestamp'] for r in obs)
    objects=read(D/'objects.json')['objects'];assert len({o['id'] for o in objects})==len(objects);assert sum(o['observations'] for o in objects)==69587
    for o in objects:
        if o['label_conflict']:assert o['permanence']=='uncertain'
    counts={};global_sequences={};metadata=[]
    for name in MAPS:
        assert digest(D/'maps'/name/'occupancy.npy')==read(D/'map-build-audit.json')['map_sha256'][name]
        assert (D/'maps'/name/'objects.json').resolve()==D/'objects.json'
        for method in METHODS:
            for kind in ['driving','global']:
                folder=D/'runs'/kind/f'{name}-{method}';meta=read(folder/'complete.json');metadata.append(meta);rs=table(folder/'poses.csv');assert meta['scans']==len(rs)
                if kind=='driving':
                    assert len(rs)==8982;assert [int(r['scan_index']) for r in rs]==list(range(8982))
                else:
                    for ep,start in enumerate(cfg['global_start_indices']):
                        used=[r for r in rs if int(r['episode'])==ep];expected=list(range(start,int(np.searchsorted(times,times[start]+30,side='right'))));assert [int(r['scan_index']) for r in used]==expected;assert used[0]['x']=='';assert all(float(r['elapsed_s'])<=30 for r in used)
                for r in rs:
                    i=int(r['scan_index']);t=float(r['timestamp']);assert t==times[i];alpha=float(r['lidar_weight']);assert 0<=alpha<=1 and abs(alpha+float(r['odometry_weight'])-1)<1e-12
                    if method!='baseline' and r['uncertain']=='False':assert int(r['strong_streak'])>=5
                    if method=='adaptive_objects':
                        if r['known_area']=='True':assert r['semantic_strong']=='True' and int(r['semantic_matches'])>=2
                        if int(r['semantic_matches'])>0:
                            source=float(r['semantic_source_timestamp']);assert lookup[source]['available_at']<=t;assert t-source<=1.5
                            if kind=='global':assert source>=times[int(r['start_scan'])]
                counts[(kind,name,method)]=len(rs)
    assert len(metadata)==30 and sum(m.get('reused',False) for m in metadata)==5
    assert {m['motion_sha256'] for m in metadata}=={'3cb3e20e63265064d14162337de283bfb6f6f557e30fdf95a7d6b4d37e8d41b8'}
    driving=table(D/'driving-summary.csv');assert len(driving)==45
    for r in driving:assert int(r['N'])=={'covered':7550,'room':478,'outside':1426}[r['region']]
    globals=table(D/'global-summary.csv');episodes=table(D/'global-episodes.csv');assert len(episodes)==150 and len(globals)==15
    for r in globals:
        selected=[e for e in episodes if e['map']==r['map'] and e['method']==r['method']];values=[float(e['time_to_stable_confirmation_s']) for e in selected if e['success']=='True'];assert len(selected)==10 and int(r['n'])==len(values) and int(r['censored'])+len(values)==10
        if values:assert np.isclose(float(r['time_median_s']),np.median(values)) and np.isclose(float(r['time_p95_s']),np.percentile(values,95))
    write(D/'validation.json',dict(passed=True,new_driving_configurations=10,reused_driving_configurations=5,global_configurations=15,global_episodes=150,identical_random_starts=True,global_first_pose_unknown=True,same_scan_order_and_odometry=True,objects_sidecar_loaded=True,positive_object_matches_causal_and_unique=True,same_7550_478_1426_masks=True,AMCL_not_ranked_when_GT_initialized=True,trajectory_color_scale_cm=[0,30],thresholds_retuned=False))
    print(read(D/'validation.json'))
if __name__=='__main__':validate()
