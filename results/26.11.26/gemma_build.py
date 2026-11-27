"""Rebuild all classifier-dependent rays/cells/tracks and spatial sidecars."""
from common import *
from gemma_classify import gate
import shutil,time,copy,importlib.util
from collections import Counter
from llm_object_classifier.localization_reverse import Experiment,CAMERAS
from maintenance.run_temporal_cells import recover_flags,accumulate_votes

def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def experiment():
 e=Experiment(ROOT/'configs/lilocbench-reverse.json');e.cache=D/'cache/gemma';e.output=D/'gemma';e.pilot['classification_model']='gemma';e.cache.mkdir(parents=True,exist_ok=True)
 for name in ['lt_changes_0','mapping']:
  src=ROOT/f'data/lilocbench-reverse/cloud-{name}.npz';dest=e.cache/src.name
  if not dest.exists():dest.symlink_to(src)
 return e

def rays_and_plan():
 gate();assert (D/'gemma/classification-audit.json').exists();e=experiment();statuses={c:read(e.cache/f'{c}-status-full.json') for c in CAMERAS};projection=e.project(statuses);a=e.arrays('lt_changes_0');cloud=e.cloud('lt_changes_0');p=cloud['points'];ids=cloud['ids'];meta=e.cfg['map'];cache=e.cache/'temporal';cache.mkdir(exist_ok=True);flags=recover_flags(e,cache);xy=np.floor((p-np.array(meta['origin'][:2]))/meta['resolution']).astype(int);good=(xy[:,0]>=0)&(xy[:,0]<meta['width'])&(xy[:,1]>=0)&(xy[:,1]<meta['height']);cells=np.full(a['ranges'].size,-1,np.int32);cells[ids[good]]=xy[good,1]*meta['width']+xy[good,0];cells=cells.reshape(a['ranges'].shape);rule=read(ROOT/'configs/lilocbench-temporal-cells.json')['rule'];votes=accumulate_votes(cells,flags,a['times'],meta['width']*meta['height'],rule);temporal=np.zeros_like(a['ranges'],bool);v=cells>=0;temporal[v]=votes['removed_cells'][cells[v]]
 # Same preserved basic rays + temporal additive + ROI conflict rule as Qwen tracking.
 base=projection['removed'][1]|temporal;M,F=votes['counts'].astype(np.int64);nc=np.array([int(x).bit_count() for x in range(8)])[votes['camera_bits'][0]];yy,xx=np.indices((meta['height'],meta['width']));cx=meta['origin'][0]+(xx.ravel()+.5)*meta['resolution'];cy=meta['origin'][1]+(yy.ravel()+.5)*meta['resolution'];roi=(cx>=5)&(cx<=13.8)&(cy>=-10.8)&(cy<=-5);eligible=(M>=3)&(nc>=2)&(M>=2*F+1)&roi;extra=np.zeros(a['ranges'].size,bool);pointroi=(p[:,0]>=5)&(p[:,0]<=13.8)&(p[:,1]>=-10.8)&(p[:,1]<=-5);extra[ids[good]]=eligible[cells.ravel()[ids[good]]]&pointroi[good];conflict=base|extra.reshape(base.shape);np.savez_compressed(e.cache/'conflict-removals.npz',removed=conflict);np.savez_compressed(e.cache/'temporal-votes.npz',**votes)
 pilot=module('pilot26',ROOT/'results/21.11.26/pilot.py');pilot.OUT=D/'cache/gemma/tracking';pilot.freeze=lambda:read(ROOT/'results/21.11.26/protocol.json');pilot.Experiment=lambda *args:experiment();pilot.load_original=pilot.load
 def load_override(path):
  p=Path(path)
  if p.parent==ROOT/'data/lilocbench-reverse' and p.name.endswith('-status-full.json'):return read(e.cache/p.name)
  return read(p)
 pilot.load=load_override;pilot.movable=lambda r:bool(r['sources']) and all(s['llm']['models'].get('gemma',{}).get('classification')=='movable' for s in r['sources']);pilot.tracking_plan();write(D/'gemma/ray-build-audit.json',dict(classifier='gemma',same_masks=True,front_removed=int(projection['removed'][0].sum()),three_removed=int(projection['removed'][1].sum()),temporal_removed=int(temporal.sum()),conflict_removed=int(conflict.sum()),tracking_clips=len(read(pilot.OUT/'02_tracking/plan.json')),new_qwen_calls=0))

def tracking_gpu():
 publication=read(D/'phase1-publication.json');assert publication['verified_remote'] and read(D/'gemma/classification-audit.json')['phase1_commit']==publication['commit'];gpu=module('gpu26',ROOT/'results/21.11.26/gpu.py');gpu.D=D/'cache/gemma/tracking';gpu.ROOT=ROOT;gpu.tracking()

def build_maps():
 gate();e=experiment();cache=e.cache;start=time.perf_counter();pilot=module('pilot26apply',ROOT/'results/21.11.26/pilot.py');pilot.OUT=cache/'tracking';pilot.freeze=lambda:read(ROOT/'results/21.11.26/protocol.json');pilot.Experiment=lambda *args:experiment();pr=pilot.Projection('lt_changes_0');base=np.load(cache/'conflict-removals.npz')['removed'];extra=np.zeros_like(base);cloud=e.cloud('lt_changes_0');p=cloud['points'];roi=np.zeros(base.size,bool);roi[cloud['ids']]=(p[:,0]>=5)&(p[:,0]<=13.8)&(p[:,1]>=-10.8)&(p[:,1]<=-5);roi=roi.reshape(base.shape)
 for seg in read(cache/'tracking/02_tracking/plan.json'):
  folder=cache/'tracking/02_tracking/predictions'/seg['segment'];audit=read(folder/'audit.json')
  for item in audit['frames']:
   if item['frame_idx']==0 or not item['accepted']:continue
   t=seg['frames'][item['frame_idx']]['timestamp'];ix=np.flatnonzero(abs(pr.a['times']+pr.laser['scan_time']/2-t)<=.105)
   from PIL import Image
   mask=np.asarray(Image.open(folder/item['mask']))>0
   for i in ix:extra[i]|=pr.mask_hits(i,t,seg['camera'],mask)&roi[i]
 tracked=base|extra;np.savez_compressed(cache/'tracked-removals.npz',removed=tracked);projection=np.load(cache/'projection.npz');e.cache=cache/'ray-build';e.cache.mkdir(exist_ok=True);e.build_map('lt_changes_0',[projection['removed'][0],projection['removed'][1],tracked],['front','three','tracked'])
 for name in ['original','empty']:
  shutil.copytree(D/'qwen/maps'/name,D/'gemma/maps'/name,dirs_exist_ok=True,symlinks=True);p=D/'gemma/maps'/name/'objects.json'
  if p.is_symlink():p.unlink()
 # Spatial observations are recomputed with Gemma's own valid image associations.
 om=module('objectmap26',ROOT/'results/21.11.26/04_object_map_localization/object_map.py');om.D=D/'gemma';om.Experiment=lambda *args:experiment();original=om.config
 def config():
  old=original();cfg=dict(map_source=str((D/'gemma/maps/tracked').relative_to(ROOT)),roi=old['roi'],mapping='lt_changes_0',classifier='gemma',object_geometry=old['object_geometry'],labels=old['labels'],input_sha256={str(p.relative_to(ROOT)):digest(p) for p in [cache/'projection.npz',D/'evaluation-mask.csv',D/'gemma/classification-audit.json']});return cfg
 om.config=config;om.build();regroup();write(D/'gemma/map-build-audit.json',dict(classifier='gemma',wall_s=time.perf_counter()-start,tracked_extra_hits=int((tracked&~base).sum()),tracking_predictions_recomputed=True,raw_sequences_unchanged=True,map_sha256={n:digest(D/'gemma/maps'/n/'occupancy.npy') for n in MAPS},unchanged_geometry_maps=['original','empty'],shared_sidecar_across_maps=True))

def regroup():
 observations=list(csv.DictReader((D/'gemma/mapping-observations.csv').open()));groups=[];buckets={};unlocated={}
 for r in observations:
  cls=object_class(r['name']);center=np.array([float(r['x']),float(r['y'])]) if r['localized']=='True' else None;chosen=None
  if center is not None:
   candidates=[g for g in buckets.get(cls,[]) if np.linalg.norm(center-g['_anchor'])<=.6]
   if candidates:chosen=min(candidates,key=lambda g:np.linalg.norm(center-g['_anchor']))
  else:chosen=unlocated.get(cls)
  if chosen is None:
   chosen=dict(id=f'obj-{len(groups)+1:05d}',**{'class':cls},observations=0,labels=Counter(),cameras=set(),aliases=set(),source_label_conflicts=0,_positions=[],_times=set(),_anchor=center);groups.append(chosen)
   if center is not None:buckets.setdefault(cls,[]).append(chosen)
   else:unlocated[cls]=chosen
  chosen['observations']+=1;chosen['labels'][r['label']]+=1;chosen['cameras'].add(r['camera']);chosen['aliases'].add(r['original_name']);chosen['source_label_conflicts']+=r['source_label_conflict']=='True'
  if center is not None:chosen['_positions'].append(center);chosen['_times'].add(float(r['timestamp']))
 for g in groups:
  hist=g['labels'];conflict=bool(hist['fixed'] and hist['movable'] or g['source_label_conflicts']);g['permanence']='uncertain' if conflict else 'fixed' if hist['fixed']>=3 else 'movable' if hist['movable']>=3 else 'uncertain';g['label_conflict']=conflict;g['labels']=dict(hist);g['cameras']=sorted(g['cameras']);g['aliases']=sorted(g['aliases']);positions=np.array(g.pop('_positions'));times=sorted(g.pop('_times'));g.pop('_anchor');reliable=False
  if len(positions):
   center=np.median(positions,axis=0);spread=float(np.linalg.norm(positions-center,axis=1).max());reliable=bool(len(times)>=3 and times[-1]-times[0]>=.5 and spread<=.8);g['position']=dict(x=float(center[0]),y=float(center[1]),bounds_xyxy=[float(positions[:,0].min()),float(positions[:,1].min()),float(positions[:,0].max()),float(positions[:,1].max())],spread_m=spread)
  else:g['position']=None
  g['position_reliable']=reliable;g['position_reliability']=dict(reliable=reliable,distinct_times=len(times));g['physical_identity_verified']=False
 write(D/'gemma/objects.json',dict(schema='lilocbench-spatial-objects-v2',classifier='gemma',source_sequence='lt_changes_0',cameras=list(CAMERAS),frame='map',objects=groups))
 write(D/'gemma/objects-audit.json',dict(final_canonical_hypotheses=len(groups),reliable_positions=sum(g['position_reliable'] for g in groups),reliable_fixed=sum(g['position_reliable'] and g['permanence']=='fixed' for g in groups),label_conflicts=sum(g['label_conflict'] for g in groups),initial_precanonical_audit='build-audit.json',normalization='same object_class and fixed 0.6 m seed merge as Qwen'))
 for name in MAPS:
  p=D/'gemma/maps'/name/'objects.json'
  if p.exists() or p.is_symlink():p.unlink()
  p.symlink_to('../../objects.json')
if __name__=='__main__':{'rays':rays_and_plan,'tracking':tracking_gpu,'maps':build_maps}[sys.argv[1]]()
