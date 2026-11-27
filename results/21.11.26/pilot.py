"""Frozen room pilot. All newly generated artifacts live beside this file."""
from pathlib import Path
import sys,json,csv,copy,time,hashlib,shutil
from functools import lru_cache
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));OUT=Path(__file__).resolve().parent
from llm_object_classifier.localization_reverse import Experiment,CAMERAS
from maintenance.run_scan_to_map import dump,csvwrite
from maintenance.run_reverse_short import sha,room
import maintenance.run_sequential_scan_to_map as track
from maintenance.run_confirmed_relocalization import ConfirmingTracker
from llm_object_classifier.localization_pilot import transform_tree,project_scan,pose_table
import yaml
ROI=[5.,-10.8,13.8,-5.]

def load(p):return json.loads(Path(p).read_text())
def save(p,v):Path(p).parent.mkdir(parents=True,exist_ok=True);dump(Path(p),v)
def freeze():
    cfg=dict(roi=ROI,seed=42,map_source='lt_changes_0',outside_roi='existing additive removals',old_removals_preserved=True,
        filter=dict(minimum_movable_epochs=3,minimum_cameras=2,epoch_gap_s=.5,conflict='M >= 2F + 1'),
        tracking=dict(model='SAM 2.1 Hiera Small VideoPredictor',max_segment_s=.6,min_seed_sam_score=.8,min_pixels=80,min_adjacent_iou=.25,min_area_ratio=.5,max_area_ratio=2.,min_object_score_logit=0.,identity_iou=.35,identity_max_gap_s=1.,independent_votes_from_propagation=0),
        depth=dict(min_cluster_hits=3,max_adjacent_range_gap_m=.15,max_cluster_spread_m=.4,nearest_cluster_only=True,mask_edge_erosion_px=2),
        online=dict(camera='camera_front',request_period_s=1.,maximum_age_s=.6,single_worker=True,availability='image timestamp + measured detection wall time; skip images while busy',uncertainty='invalid/truncated output or no depth cluster => raw scan',scope='whole recording; fixed periodic image schedule, independent of GT and evaluation ROI',map_frozen='step 2'),
        evaluation=dict(N_room=478,position_m=.1,yaw_deg=4.,geometry_tolerance_m=.1,missing='failure',mask='docs/lilocbench-relocalization/scan-coverage.csv'),
        scan_sha256=sha(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz'),mapping_sha256=sha(ROOT/'data/lilocbench-filtered-map/lt_changes_0/raw.npz'),
        evidence_sha256=sha(ROOT/'data/lilocbench-temporal-cells/cell-evidence.npz'),coverage_sha256=sha(ROOT/'docs/lilocbench-relocalization/scan-coverage.csv'),
        localizer=load(ROOT/'configs/lilocbench-tracking.json'),matcher=load(ROOT/'configs/lilocbench-scan-to-map.json'),confirmation=load(ROOT/'configs/lilocbench-relocalization.json')['confirmation'])
    path=OUT/'protocol.json'
    if path.exists():assert load(path)==cfg,'Frozen protocol changed'
    else:save(path,cfg)
    return cfg

def map_build(name,mask,stage):
    dest=OUT/stage;e=Experiment(ROOT/'configs/lilocbench-reverse.json');e.cache=dest/'ray_cache'/name;e.output=dest
    e.cache.mkdir(parents=True,exist_ok=True)
    e.build_map('lt_changes_0',[mask],[name]);np.savez_compressed(dest/f'{name}-removals.npz',removed=mask)

def geometry(name,mask,stage,prev=None):
    e=Experiment(ROOT/'configs/lilocbench-reverse.json');cloud=e.cloud('lt_changes_0');p=cloud['points'];ids=cloud['ids'];lab=np.load(ROOT/'data/lilocbench-temporal-cells/reference-labels.npy');keep=~mask.ravel()[ids];rows=[]
    for region,s in [('whole',np.ones(len(p),bool)),('room',room(p,ROI))]:
        count=np.bincount(lab[s&keep],minlength=4);row=dict(variant=name,region=region,retained_hits=int(count.sum()),matched_hits=int(count[0]),excess_free_hits=int(count[1]),unobserved_hits=int(count[2]),other_observed_hits=int(count[3]))
        if prev is not None:
            pk=~prev.ravel()[ids];row.update(matching_hits_lost=int((s&pk&~keep&(lab==0)).sum()),excess_removed=int((s&pk&~keep&(lab==1)).sum()),reintroduced=int((s&~pk&keep).sum()),retained_reference_percent=100*int((s&pk&keep&(lab==0)).sum())/int((s&pk&(lab==0)).sum()))
        rows.append(row)
    csvwrite(OUT/stage/f'{name}-geometry.csv',rows)

def prepare():
    freeze();start=time.perf_counter();d=OUT/'01_filter';e=Experiment(ROOT/'configs/lilocbench-reverse.json');a=e.arrays('lt_changes_0');cloud=e.cloud('lt_changes_0');p=cloud['points'];ids=cloud['ids'];meta=e.cfg['map']
    old=np.load(e.cache/'projection.npz')['removed'][1];temporal=np.load(ROOT/'data/lilocbench-temporal-cells/removed.npz')['removed'];add=old|temporal
    ev=np.load(ROOT/'data/lilocbench-temporal-cells/cell-evidence.npz');M,F=ev['counts'].astype(np.int64);bits=ev['camera_bits'][0];nc=np.array([int(x).bit_count() for x in range(8)])[bits]
    y,x=np.indices((meta['height'],meta['width']));cx=meta['origin'][0]+(x.ravel()+.5)*meta['resolution'];cy=meta['origin'][1]+(y.ravel()+.5)*meta['resolution'];cellroom=(cx>=ROI[0])&(cx<=ROI[2])&(cy>=ROI[1])&(cy<=ROI[3]);eligible=(M>=3)&(nc>=2)&(M>=2*F+1)&cellroom
    xy=np.floor((p-np.array(meta['origin'][:2]))/meta['resolution']).astype(int);cell=xy[:,1]*meta['width']+xy[:,0];good=(xy[:,0]>=0)&(xy[:,0]<meta['width'])&(xy[:,1]>=0)&(xy[:,1]<meta['height']);extra=np.zeros(a['ranges'].size,bool);extra[ids[good]]=eligible[cell[good]]&room(p[good],ROI);new=add|extra.reshape(old.shape)
    assert not (add&~new).any();assert not ((new^add).ravel()[ids]&~room(p,ROI)).any()
    csvwrite(d/'changed-cells.csv',[dict(cell_id=int(i),x=float(cx[i]),y=float(cy[i]),M=int(M[i]),F=int(F[i]),cameras=int(nc[i])) for i in np.flatnonzero(eligible&(F>0))])
    save(d/'filter-audit.json',dict(previously_protected_cells_changed=int((eligible&(F>0)).sum()),new_removed_hits=int((new&~add).sum()),old_removals_preserved=True,outside_roi_unchanged=True))
    for name,src,mask in [('original',e.output/'maps/original',np.zeros_like(old)),('three',e.output/'maps/three',old),('additive',ROOT/'data/lilocbench-ablations/map-build/maps/additive',add)]:
        shutil.copytree(src,d/'maps'/name,dirs_exist_ok=True);np.savez_compressed(d/f'{name}-removals.npz',removed=mask);geometry(name,mask,'01_filter')
    # Technical short-segment integration before the full map.
    j=int(np.flatnonzero(room(a['gt'],ROI))[0]);short=copy.copy(e);short.cache=d/'smoke-map-cache';short.output=d/'smoke-map';short.cache.mkdir(exist_ok=True)
    short.arrays=lambda seq:{k:v[j:j+30] if v.ndim and len(v)==len(a['times']) else v for k,v in a.items()}
    short.build_map('lt_changes_0',[add[j:j+30],new[j:j+30]],['additive','conflict']);save(d/'map-smoke.json',dict(passed=True,first_scan=j,scans=30))
    map_build('conflict',new,'01_filter');geometry('conflict',new,'01_filter',add);save(d/'build-runtime.json',dict(wall_s=time.perf_counter()-start))

@lru_cache(maxsize=8)
def report(path):return {f['frame_id']:f for f in load(path)['frames']}

def movable(region):return bool(region['sources']) and all(s['llm']['models'].get('qwen35-27b-q4',{}).get('classification')=='movable' for s in region['sources'])
def mask_iou(a,b):return float((a&b).sum()/max(1,(a|b).sum()))

def tracking_plan():
    cfg=freeze();d=OUT/'02_tracking';a=np.load(ROOT/'data/lilocbench-filtered-map/lt_changes_0/raw.npz');inside=room(a['gt'],ROI);times=a['times'][inside];segments=[];vocab=set();registry=[]
    for camera in CAMERAS:
        statuses=load(ROOT/f'data/lilocbench-reverse/{camera}-status-full.json');status={r['path']:r for r in statuses};images=sorted((ROOT/f'data/lilocbench-pilot/lt_changes_0/{camera}/color/images').glob('*.png'));frames=[p for p in images if np.min(abs(times-float(p.stem)))<.7];previous=[];nextid=1;cursor=-np.inf
        for p in frames:
            t=float(p.stem)
            if t<cursor:continue
            s=status.get(str(p))
            if not s or not s['classification_valid'] or not s.get('mask_report'):continue
            f=report(s['mask_report'])[s['frame_id']];seeds=[];used=set();current=[]
            for r in f['regions']:
                if not movable(r) or r.get('sam_score',0)<.8 or r['mask_area_pixels']<80:continue
                mp=Path(s['mask_report']).parent/r['mask_path'];assert sha(mp)==r['mask_sha256'];m=np.asarray(Image.open(mp))>0
                candidates=[(mask_iou(m,pm),oid) for pt,pm,oid in previous if t-pt<=1. and oid not in used];score,oid=max(candidates,default=(0,None))
                if score<.35:oid=nextid;nextid+=1
                used.add(oid);current.append((t,m,oid));vocab.add(r['label']);seeds.append(dict(id=oid,label=r['label'],mask=str(mp),mask_sha256=r['mask_sha256']))
                registry.append(dict(camera=camera,timestamp=t,id=oid,label=r['label'],association_iou=score))
            previous=current
            if not seeds:continue
            future=[q for q in frames if t<=float(q.stem)<=t+.6]
            if len(future)<2:continue
            sid=f'{camera}-{len(segments):04d}';folder=d/'clips'/sid;folder.mkdir(parents=True,exist_ok=True)
            for k,q in enumerate(future):
                jpg=folder/f'{k:05d}.jpg';Image.open(q).convert('RGB').save(jpg,quality=95)
            segments.append(dict(segment=sid,camera=camera,video=str(folder),frames=[dict(path=str(q),timestamp=float(q.stem)) for q in future],seeds=seeds));cursor=float(future[-1].stem)+1e-6
    save(d/'plan.json',segments);save(d/'movable-vocabulary.json',sorted(vocab));csvwrite(d/'identity-associations.csv',registry);print('tracking plan',len(segments),'clips',sum(len(s['frames']) for s in segments),'frames',len(vocab),'phrases',flush=True)

def depth_select(ranges,candidates):
    """Nearest contiguous range cluster; never use a 2D mask to erase a wall."""
    ix=np.flatnonzero(candidates&np.isfinite(ranges));groups=[];g=[]
    for i in ix:
        if g and (i-g[-1]>1 or abs(float(ranges[i]-ranges[g[-1]]))>.15):
            if len(g)>=3 and np.ptp(ranges[g])<=.4:groups.append(g)
            g=[]
        g.append(int(i))
    if len(g)>=3 and np.ptp(ranges[g])<=.4:groups.append(g)
    keep=np.zeros(len(ranges),bool)
    if groups:keep[min(groups,key=lambda x:float(np.median(ranges[x])))]=True
    return keep

class Projection:
    def __init__(self,sequence):
        self.seq=sequence;self.e=Experiment(ROOT/'configs/lilocbench-reverse.json');self.a=self.e.arrays(sequence);self.laser=self.e.laser(sequence);self.folder=self.e.data/sequence
        self.tree=transform_tree(yaml.safe_load((self.folder/'transformations.yaml').read_text()));self.ot,self.op,_=pose_table(self.folder/'dingo_velocity_controller/odom.txt')
    def uv(self,i,t,camera):
        intr=yaml.safe_load((self.folder/camera/'color/intrinsics.yaml').read_text());return project_scan(self.a['ranges'][i],self.a['times'][i],t,self.laser,self.tree('base_link','scan_front_link'),self.tree('base_link',camera+'_color_optical_frame'),intr,self.ot,self.op,self.e.pilot['pose_max_gap'])
    def mask_hits(self,i,t,camera,mask):
        from scipy.ndimage import binary_erosion
        mask=binary_erosion(mask,iterations=2);uv,visible=self.uv(i,t,camera);px=np.floor(uv[visible]).astype(int);hit=np.zeros(len(visible),bool);hit[visible]=mask[px[:,1],px[:,0]];return depth_select(self.a['ranges'][i],hit)

def tracking_apply():
    freeze();d=OUT/'02_tracking';start=time.perf_counter();pr=Projection('lt_changes_0');base=np.load(OUT/'01_filter/conflict-removals.npz')['removed'];extra=np.zeros_like(base);rows=[]
    cloud=pr.e.cloud('lt_changes_0');rflat=np.zeros(base.size,bool);rflat[cloud['ids']]=room(cloud['points'],ROI);roi=rflat.reshape(base.shape)
    for s in load(d/'plan.json'):
        audit=load(d/'predictions'/s['segment']/'audit.json')
        for item in audit['frames']:
            if item['frame_idx']==0 or not item['accepted']:continue
            t=s['frames'][item['frame_idx']]['timestamp'];ids=np.flatnonzero(abs(pr.a['times']+pr.laser['scan_time']/2-t)<=.105)
            mask=np.asarray(Image.open(d/'predictions'/s['segment']/item['mask']))>0
            for i in ids:
                hit=pr.mask_hits(i,t,s['camera'],mask)&roi[i];extra[i]|=hit;rows.append(dict(segment=s['segment'],object_id=item['id'],timestamp=t,scan_index=int(i),depth_hits=int(hit.sum())))
    new=base|extra;assert not (base&~new).any();assert not ((new^base)&~roi).any()
    csvwrite(d/'depth-associations.csv',rows);save(d/'apply-audit.json',dict(propagation_new_independent_votes=0,new_removed_hits=int((new&~base).sum()),depth_guard=True,outside_roi_unchanged=True,wall_s=time.perf_counter()-start))
    map_build('tracked',new,'02_tracking');geometry('tracked',new,'02_tracking',base)

def evaluate(name,stage,reuse=None):
    cfg=freeze();d=OUT/stage;dest=d/'localization'/name;dest.mkdir(parents=True,exist_ok=True);start=time.perf_counter()
    if (dest/'summary.json').exists():
        print('Completed run preserved:',name,flush=True);return
    if reuse:
        folder=ROOT/reuse;srcname='tracked' if name.startswith('online_') else name
        shutil.copyfile(folder/f'{srcname}-wheel_odometry.csv',dest/f'{name}-wheel_odometry.csv');shutil.copyfile(folder/f'{srcname}-wheel_odometry-audit.json',dest/f'{name}-wheel_odometry-audit.json')
        audit=load(dest/f'{name}-wheel_odometry-audit.json');assert audit['scan_sha256']==cfg['scan_sha256'];assert audit['map_sha256']==sha(d/'maps'/name/'occupancy.npy')
    else:
        base=copy.deepcopy(cfg['matcher']);base['maps']=str((d/'maps').relative_to(ROOT));
        if name=='online_filtered':base['raw']=str((d/'filtered_scans').relative_to(ROOT))
        tc=copy.deepcopy(cfg['localizer']);tc['cache']=str(dest.relative_to(ROOT));tc['smoke_scans']=120
        track.Tracker=lambda engine,setting,candidates:ConfirmingTracker(engine,setting,candidates,cfg['confirmation'])
        track.run_case(name,'wheel_odometry',tc,base,'smoke');save(dest/'smoke-passed.json',dict(passed=True,scans=120));track.run_case(name,'wheel_odometry',tc,base,'full')
        for p in (dest/'full').glob('*'):shutil.copyfile(p,dest/p.name)
    rows=track.load_rows(dest,dict(variants=[name],modes=['wheel_odometry']));selection=list(csv.DictReader((ROOT/cfg['evaluation']['mask']).open()));assert len(rows)==len(selection)==8982
    for r,s in zip(rows,selection):
        assert r['scan_index']==int(s['scan_index']) and r['timestamp']==float(s['timestamp']);r['covered']=s['covered']=='True';r['source_case']=r['case'];r['case']=name+'-wheel_odometry';r['map']=name
    chosen=[r for r in rows if r['has_gt'] and r['covered'] and r['room']];assert len(chosen)==478;est=[r for r in chosen if r['has_estimate']]
    stat=dict(variant=name,n=sum(r['success'] for r in chosen),N=478,missing=478-len(est),rmse_position_cm=float(np.sqrt(np.mean([r['position_error_cm']**2 for r in est]))),p95_position_cm=float(np.percentile([r['position_error_cm'] for r in est],95)),rmse_yaw_deg=float(np.sqrt(np.mean([r['yaw_error_deg']**2 for r in est]))),p95_yaw_deg=float(np.percentile([r['yaw_error_deg'] for r in est],95)),processing_sum_s=sum(r['processing_s'] for r in rows),reuse=bool(reuse),wall_s=time.perf_counter()-start)
    save(dest/'summary.json',stat);csvwrite(dest/'poses.csv',rows);csvwrite(dest/'room-poses.csv',chosen);plots(name,stage,rows);print(stat,flush=True)

def plots(name,stage,rows):
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    d=OUT/stage;dest=d/'localization'/name;cfg=freeze();meta=cfg['matcher']['map'];extent=[-25,25,-25,25];grid=np.load(d/'maps'/name/'occupancy.npy');ref=np.load(ROOT/'results/lilocbench-reverse/maps/empty/occupancy.npy')
    fig,axes=plt.subplots(1,2,figsize=(12,4.8))
    for ax,g,title in zip(axes,[ref,grid],['reference mapping',name]):
        ax.imshow(np.where(g==100,0,np.where(g==0,1,.7)),origin='lower',extent=extent,cmap='gray',vmin=0,vmax=1);ax.set(xlim=(5,13.8),ylim=(-10.8,-5),aspect='equal',title=title,xlabel='x [m]',ylabel='y [m]')
    fig.tight_layout();fig.savefig(dest/'room-map.png',dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,6));ax.imshow(np.where(grid==100,0,np.where(grid==0,1,.7)),origin='lower',extent=extent,cmap='gray',vmin=0,vmax=1)
    ax.plot([r['gt_x'] for r in rows],[r['gt_y'] for r in rows],color='green',lw=1,label='reference');ax.plot([r['x'] for r in rows],[r['y'] for r in rows],color='royalblue',lw=.8,label='estimated');ax.set(xlim=(3,16),ylim=(-13,-3),aspect='equal',title=name);ax.legend();fig.tight_layout();fig.savefig(dest/'trajectory.png',dpi=160);plt.close(fig)
    chosen=[r for r in rows if r['covered'] and r['room'] and r['has_gt']];fig,axes=plt.subplots(2,1,figsize=(10,6),sharex=True);t0=rows[0]['timestamp']
    for ax,key,threshold,label in zip(axes,['position_error_cm','yaw_error_deg'],[10,4],['position [cm]','yaw [deg]']):
        ax.plot([r['timestamp']-t0 for r in chosen],[r[key] for r in chosen]);ax.axhline(threshold,c='red',ls='--');ax.set(ylabel=label)
    axes[-1].set_xlabel('recording time [s]');fig.tight_layout();fig.savefig(dest/'errors.png',dpi=160);plt.close(fig)

def online_apply():
    cfg=freeze();d=OUT/'03_online_scan';start=time.perf_counter();pr=Projection('static_0');a=pr.a;original=a['ranges'].copy();removed=np.zeros(original.shape,bool);records=[load(p) for p in sorted((d/'detections').glob('*.json'))];records=[r for r in records if r['status']=='ok'];records.sort(key=lambda r:r['available_at']);rows=[];j=0;current=None
    for i,t in enumerate(a['times']):
        tick=time.perf_counter()
        while j<len(records) and records[j]['available_at']<=t:
            if current is None or records[j]['timestamp']>current['timestamp']:current=records[j]
            j+=1
        fresh=current is not None and 0<=t-current['timestamp']<=cfg['online']['maximum_age_s']
        if fresh and current['boxes']:
            uv,visible=pr.uv(i,current['timestamp'],'camera_front')
            for box in current['boxes']:
                x0,y0,x1,y1=box['box'];candidate=visible&(uv[:,0]>=x0+2)&(uv[:,0]<=x1-2)&(uv[:,1]>=y0+2)&(uv[:,1]<=y1-2)
                removed[i]|=depth_select(original[i],candidate)
        rows.append(dict(scan_index=i,timestamp=float(t),source_timestamp=current['timestamp'] if current else None,available_at=current['available_at'] if current else None,fresh=bool(fresh),removed_hits=int(removed[i].sum()),fallback_raw=not bool(removed[i].any()),filtering_s=time.perf_counter()-tick))
    a['ranges']=original.copy();a['ranges'][removed]=np.nan;dest=d/'filtered_scans';dest.mkdir(exist_ok=True);np.savez_compressed(dest/'raw.npz',**a);shutil.copyfile(ROOT/'data/lilocbench-filtered-map/static_0/raw.json',dest/'raw.json')
    for key in ['times','odom','gt','has_gt']:assert np.array_equal(a[key],pr.e.arrays('static_0')[key],equal_nan=True)
    assert all(r['available_at'] is None or r['available_at']<=r['timestamp'] for r in rows)
    csvwrite(d/'scan-filtering.csv',rows);np.savez_compressed(d/'scan-removals.npz',removed=removed)
    for name in ['online_raw','online_filtered']:shutil.copytree(OUT/'02_tracking/maps/tracked',d/'maps'/name,dirs_exist_ok=True)
    detection=[r['detection_s'] for r in records];save(d/'filter-audit.json',dict(scans=len(rows),filtered_scans=sum(not r['fallback_raw'] for r in rows),removed_hits=int(removed.sum()),future_detections_used=0,same_odometry_and_timestamps=True,frozen_map_sha256=sha(OUT/'02_tracking/maps/tracked/occupancy.npy'),detection_median_s=float(np.median(detection)) if detection else None,detection_p95_s=float(np.percentile(detection,95)) if detection else None,filtering_sum_s=sum(r['filtering_s'] for r in rows),filtering_p95_s=float(np.percentile([r['filtering_s'] for r in rows],95)),wall_s=time.perf_counter()-start))

if __name__=='__main__':
    action=sys.argv[1]
    if action=='prepare':prepare()
    elif action=='tracking-plan':tracking_plan()
    elif action=='tracking-apply':tracking_apply()
    elif action=='evaluate':evaluate(*sys.argv[2:])
    elif action=='online-apply':online_apply()
