"""SAM video IDs come from reliable real observations; fixed tags always persist."""
from base import *
from PIL import Image
import importlib.util

def plan():
 freeze();assert not (D/'02_tracking/plan.json').exists();objects={o['id']:o for o in read(D/'objects.json')['objects']};records=read(D/'cache/records.json');segments=[]
 for c in CAMERAS:
  images=sorted((ROOT/f'data/lilocbench-pilot/lt_changes_0/{c}/color/images').glob('*.png'));cursor=-np.inf
  for rec in sorted([r for r in records if r['camera']==c],key=lambda r:r['timestamp']):
   t=rec['timestamp']
   if t<cursor:continue
   seeds={}
   for r in sorted(rec['regions'],key=lambda r:-r['sam_score']):
    oid=r['object_id']
    if oid is None:continue
    obj=objects[oid]
    if r['label']!='movable' and not (c=='camera_front' and obj['front_fixed']):continue
    if oid not in seeds:seeds[oid]=dict(id=oid,label='fixed(front)' if obj['front_fixed'] else r['name'],mask=r['mask_path'],mask_sha256=r['mask_sha256'],front_fixed=obj['front_fixed'])
   if not seeds:continue
   future=[p for p in images if t-1e-6<=float(p.stem)<=t+.6]
   if len(future)<2 or abs(float(future[0].stem)-t)>1e-5:continue
   sid=f'{c}-{len(segments):05d}';folder=D/'02_tracking/clips'/sid;folder.mkdir(parents=True,exist_ok=True)
   for k,p in enumerate(future):Image.open(p).convert('RGB').save(folder/f'{k:05d}.jpg',quality=95)
   segments.append(dict(segment=sid,camera=c,video=str(folder),frames=[dict(path=str(p),timestamp=float(p.stem)) for p in future],seeds=list(seeds.values())));cursor=float(future[-1].stem)+1e-6
 write(D/'02_tracking/plan.json',segments);write(D/'02_tracking/plan-audit.json',dict(clips=len(segments),frames=sum(len(s['frames']) for s in segments),global_spatial_ids=True,front_fixed_tags_persist=True,independent_votes_from_propagation=0));print('TRACKING PLAN',len(segments),flush=True)
def gpu():
 spec=importlib.util.spec_from_file_location('shared_gpu',D/'video_worker.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.D=D;m.ROOT=ROOT;m.tracking('--smoke' in sys.argv)
if __name__=='__main__':{'plan':plan,'gpu':gpu}[sys.argv[1]]()
