"""Recover reliable mask-associated object identities; no model calls."""
from base import *
from scipy.spatial import cKDTree

def prepare():
 cfg=freeze();assert not (D/'observations-audit.json').exists(),'Completed observations must be reused';pr=Projection();records=[];objects=[];buckets={};fixed=[];start=time.perf_counter();serial=0
 # Chronological multi-camera observations; simultaneous cameras are not a new position.
 jobs=[]
 for ci,c in enumerate(CAMERAS):
  linked={}
  for i,t in enumerate(pr.saved['association'][:,ci]):
   if np.isfinite(t):linked.setdefault(float(t),[]).append(i)
  for t,indices in linked.items():jobs.append((t,c,min(indices,key=lambda i:abs(pr.a['times'][i]+pr.laser['scan_time']/2-t))))
 for t,c,i in sorted(jobs):
  row=pr.lookup[c][t];frame=report(row['mask_report'])[row['frame_id']];uv,visible=pr.uv(i,t,c);odom,valid=interpolate(pr.ot,pr.op,[t],.15);regions=[]
  if not valid[0]:continue
  for r in frame['regions']:
   labels=[s['llm']['models'].get('gemma',{}).get('classification') for s in r['sources']];label=labels[0] if labels and all(x==labels[0] for x in labels) else 'uncertain'
   if label not in ['fixed','movable'] or r.get('sam_score',0)<.85 or r.get('mask_area_pixels',0)<80:continue
   path=str((Path(row['mask_report']).parent/r['mask_path']).resolve());assert digest(path)==r['mask_sha256'];selected=pr.selected(i,uv,visible,path)
   if c=='camera_front' and label=='fixed' and selected.sum()>=3:fixed.append(pr.world[i,selected])
   group=cluster_hits(pr.a['ranges'][i],selected);oid=None;center=None
   if group:
    pts=pr.world[i,group];candidate=np.median(pts,axis=0)
    if np.linalg.norm(pts-candidate,axis=1).max()<=.5:
     center=candidate;cls=object_class(r['label']);possible=sorted([(float(np.linalg.norm(candidate-np.array(objects[j]['anchor']))),j) for j in buckets.get(cls,[]) if np.linalg.norm(candidate-np.array(objects[j]['anchor']))<=.6]);chosen=possible[0][1] if possible and (len(possible)==1 or possible[1][0]-possible[0][0]>=.15) else None
     if chosen is None:
      chosen=len(objects);objects.append(dict(id=chosen+1,**{'class':cls},anchor=candidate.tolist(),front_fixed=False,observations=[],confirmed_at=None));buckets.setdefault(cls,[]).append(chosen)
     obj=objects[chosen];oid=obj['id'];obj['front_fixed']|=c=='camera_front' and label=='fixed';obj['observations'].append(dict(timestamp=float(t),camera=c,frame_id=row['frame_id'],region_id=r['region_id'],label=label,robot_xy=odom[0,:2].tolist(),independent=True))
   regions.append(dict(region_id=r['region_id'],label=label,name=r['label'],object_id=oid,mask_path=path,mask_sha256=r['mask_sha256'],sam_score=r['sam_score'],pixels=r['mask_area_pixels'],center=center.tolist() if center is not None else None))
  records.append(dict(camera=c,timestamp=float(t),scan_index=int(i),frame_id=row['frame_id'],path=row['path'],regions=regions))
  serial+=1
  if serial%1000==0:print('observations',serial,'/',len(jobs),flush=True)
 for obj in objects:obj['confirmed_at']=confirmed_at(obj['observations'])
 points=np.concatenate(fixed) if fixed else np.empty((0,2));_,ix=np.unique(np.floor(points/.025).astype(int),axis=0,return_index=True);points=points[ix];(D/'cache').mkdir(exist_ok=True);np.save(D/'cache/front-fixed-points.npy',points);write(D/'cache/records.json',records);write(D/'objects.json',dict(source_sequence='lt_changes_0',cameras=list(CAMERAS),identity='class + closest spatial support <=0.6m; ambiguous associations split; not certified physical identity',objects=objects));write(D/'observations-audit.json',dict(records=len(records),objects=len(objects),front_fixed_objects=sum(o['front_fixed'] for o in objects),repeat_confirmed=sum(o['confirmed_at'] is not None for o in objects),fixed_front_surface_points=len(points),registered_rgbd_found=False,new_gemma_calls=0,new_qwen_calls=0,new_florence_calls=0,new_sam_image_calls=0,wall_s=time.perf_counter()-start));print(read(D/'observations-audit.json'),flush=True)
if __name__=='__main__':prepare()
