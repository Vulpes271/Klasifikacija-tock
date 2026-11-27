"""Conservative front-primary removals; foreground and repeat-confirmed sides."""
from base import *
from scipy.spatial import cKDTree
import shutil

def nearby(points,pr):
 guard=np.zeros(pr.a['ranges'].size,bool)
 if len(points):guard[pr.ids]=cKDTree(points).query(pr.points,workers=1)[0]<=.15
 return guard.reshape(pr.a['ranges'].shape)

def basic(pr):
 objects={o['id']:o for o in read(D/'objects.json')['objects']};records={(r['camera'],r['timestamp']):r for r in read(D/'cache/records.json')};front=pr.saved['removed'][0];old=pr.saved['removed'][1];extra=old&~front;guard=nearby(np.load(D/'cache/front-fixed-points.npy'),pr);direct=np.zeros_like(guard);approved=np.zeros_like(guard);bycam=np.zeros((2,*guard.shape),bool);tick=time.perf_counter()
 for i in range(len(front)):
  for ci,c in enumerate(CAMERAS):
   t=pr.saved['association'][i,ci]
   if not np.isfinite(t):continue
   rec=records.get((c,float(t)))
   if not rec:continue
   # Front masks are also evaluated where the old fused filter removed no hit.
   if ci>0 and not extra[i].any() and not (pr.saved['decisions'][ci,i]>0).any():continue
   uv,visible=pr.uv(i,t,c)
   for r in rec['regions']:
    obj=objects.get(r['object_id']);fixed_id=obj is not None and obj['front_fixed']
    if ci>0 and r['label']!='movable' and not fixed_id:continue
    selected=pr.selected(i,uv,visible,r['mask_path'])
    if (ci==0 and r['label']=='fixed') or fixed_id:
     guard[i]|=selected
     if ci==0:direct[i]|=selected
     continue
    if ci==0 or obj is None or not allow_side(obj,float(t)):continue
    ids=cluster_hits(pr.a['ranges'][i],selected)
    if not ids:continue
    ids=np.array(ids,int);ids=ids[np.linalg.norm(pr.world[i,ids]-np.array(obj['anchor']),axis=1)<=.8];bycam[ci-1,i,ids]=True;approved[i,ids]=True
  if (i+1)%1500==0:print('corrected rays',i+1,'/',len(front),flush=True)
 side_allowed=extra&approved;removed=(front|side_allowed)&~guard;rawside=(pr.saved['decisions'][1:]>0).any(axis=0)&~front;rows=[]
 for i,t in enumerate(pr.a['times']):rows.append(dict(scan_index=i,timestamp=float(t),old_front_removed=int(front[i].sum()),old_three_removed=int(old[i].sum()),side_requests_unique=int(rawside[i].sum()),side_requests_blocked_front=int((rawside[i]&guard[i]).sum()),side_requests_blocked_direct=int((rawside[i]&direct[i]).sum()),side_requests_blocked_spatial_only=int((rawside[i]&guard[i]&~direct[i]).sum()),confirmed_side_candidates_blocked_front=int((side_allowed[i]&guard[i]).sum()),unconfirmed_or_unreliable_side_held=int((extra[i]&~approved[i]&~guard[i]).sum()),new_removed=int(removed[i].sum()),new_side_removed=int((removed[i]&~front[i]).sum())))
 csvwrite(D/'filter-by-scan.csv',rows);np.savez_compressed(D/'cache/corrected.npz',removed=removed,guard=guard,approved_side=side_allowed,rawside=rawside,direct=direct);write(D/'filter-audit.json',dict(scans=len(rows),new_removed=int(removed.sum()),front_blocked_unique=sum(r['side_requests_blocked_front'] for r in rows),front_direct_blocked=sum(r['side_requests_blocked_direct'] for r in rows),front_spatial_only_blocked=sum(r['side_requests_blocked_spatial_only'] for r in rows),confirmed_side_blocked=sum(r['confirmed_side_candidates_blocked_front'] for r in rows),side_unconfirmed_held=sum(r['unconfirmed_or_unreliable_side_held'] for r in rows),front_priority_restores_old_side_vetoed_front_hits=int((front&~old&removed).sum()),registered_rgbd_used=False,propagations_as_independent_votes=0,wall_s=time.perf_counter()-tick));return removed

def tracked(pr):
 from PIL import Image
 from scipy.ndimage import binary_erosion
 objects={o['id']:o for o in read(D/'objects.json')['objects']};saved=np.load(D/'cache/corrected.npz');base=saved['removed'];guard=saved['guard'].copy();candidate=np.zeros_like(base);side_candidates=np.zeros_like(base);fixedpoints=[];rows=[];tick=time.perf_counter()
 for seg in read(D/'02_tracking/plan.json'):
  folder=D/'02_tracking/predictions'/seg['segment'];audit=read(folder/'audit.json');seeds={s['id']:s for s in seg['seeds']}
  for item in audit['frames']:
   if item['frame_idx']==0 or not item['accepted']:continue
   seed=seeds[item['id']];obj=objects[seed['id']];t=seg['frames'][item['frame_idx']]['timestamp'];isfixed=obj['front_fixed'];side=seg['camera']!='camera_front'
   if not isfixed and side and not allow_side(obj,t):continue
   m=np.asarray(Image.open(folder/item['mask']))>0;ix=np.flatnonzero(abs(pr.a['times']+pr.laser['scan_time']/2-t)<=.05)
   for i in ix:
    uv,visible=pr.uv(i,t,seg['camera']);px=np.floor(uv[visible]).astype(int);hit=np.zeros(len(visible),bool);source=m if isfixed else binary_erosion(m,iterations=2);hit[visible]=source[px[:,1],px[:,0]];hit&=np.isfinite(pr.world[i]).all(axis=1)
    if isfixed:
     guard[i]|=hit
     if hit.sum()>=3:fixedpoints.append(pr.world[i,hit])
     n=int(hit.sum())
    else:
     ids=cluster_hits(pr.a['ranges'][i],hit);ids=np.array(ids,int);ids=ids[np.linalg.norm(pr.world[i,ids]-np.array(obj['anchor']),axis=1)<=.8];candidate[i,ids]=True
     if side:side_candidates[i,ids]=True
     n=len(ids)
    rows.append(dict(segment=seg['segment'],camera=seg['camera'],object_id=seed['id'],frame_idx=item['frame_idx'],timestamp=t,scan_index=int(i),front_fixed_identity=isfixed,repeat_confirmed_at=obj['confirmed_at'],independent_vote=False,hits=n))
 if fixedpoints:guard|=nearby(np.concatenate(fixedpoints),pr)
 removed=(base|candidate)&~guard;assert not (removed&guard).any();csvwrite(D/'tracking-associations.csv',rows);np.savez_compressed(D/'cache/corrected_tracking.npz',removed=removed,guard=guard,side_candidates=side_candidates);write(D/'tracking-audit.json',dict(propagation_new_independent_votes=0,front_fixed_identity_persisted=True,new_removed=int(removed.sum()),added_hits=int((removed&~base).sum()),restored_by_propagated_front_fixed=int((base&~removed).sum()),propagated_side_candidates_blocked_front=int((side_candidates&guard).sum()),front_blocked_unique=int(((saved['rawside']|side_candidates)&guard).sum()),wall_s=time.perf_counter()-tick));return removed

def maps():
 cfg=freeze();pr=Projection();assert not (D/'map-build-audit.json').exists(),'Map build already complete'
 first=np.load(D/'cache/corrected.npz')['removed'] if (D/'cache/corrected.npz').exists() else basic(pr);second=tracked(pr);e=pr.e;e.cache=D/'cache/ray-build';e.cache.mkdir(exist_ok=True);e.output=D/'new';e.build_map('lt_changes_0',[first,second],['corrected','corrected_tracking']);parent=D/'new';link=parent/'objects.json'
 if not link.exists():link.symlink_to('../objects.json')
 for name in ['front','three']:shutil.copytree(P/'gemma/maps'/name,parent/'maps'/name,dirs_exist_ok=True,symlinks=True)
 for name in ['corrected','corrected_tracking']:(parent/'maps'/name/'objects.json').symlink_to('../../objects.json')
 write(D/'map-build-audit.json',dict(source_sequence='lt_changes_0',same_lidar_integrator=True,map_sha256={n:digest(parent/'maps'/n/'occupancy.npy') for n in ['front','three','corrected','corrected_tracking']},new_gemma_calls=0,new_florence_calls=0,mask_propagation_only_new_inference=True));print('MAPS COMPLETE',flush=True)
if __name__=='__main__':
 if sys.argv[1]=='basic':
  if not (D/'cache/corrected.npz').exists():basic(Projection())
 else:maps()
