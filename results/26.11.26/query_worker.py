"""Native Florence OD + SAM, sequential cameras, measured causal group latency.

No queue: busy schedules are dropped. The archive fetch and PNG persistence are
outside inference timing; decode, transfers, grounding, SAM and projection are in.
Raw native outputs and masks are saved locally and never replaced by propagation.
"""
from common import *
import time,urllib.request,zipfile,os
from PIL import Image
import yaml
from llm_object_classifier.localization_pilot import pose_table,interpolate,transform_tree,project_scan,scan_points
from llm_object_classifier.lilocbench_data import Downloads,RemoteZip,BASE
sys.path.insert(0,str(ROOT/'results/21.11.26/04_object_map_localization'))
from object_map import cluster_hits
CAMERAS=['camera_front','camera_left','camera_right']
class Images:
 def __init__(self):
  index=read(ROOT/'data/lilocbench-pilot/archive-index-static_0.json');self.members={c:sorted([n for n in index if n.startswith(c+'/color/images/') and n.endswith('.png')],key=lambda n:float(Path(n).stem)) for c in CAMERAS};self.stamps={c:np.array([float(Path(n).stem) for n in ns]) for c,ns in self.members.items()};self.paths={};self.archive=None
  for base in [ROOT/'data/lilocbench-pilot',ROOT/'results/21.11.26/03_online_scan/rgb',D/'cache/rgb',ROOT/'results/21.11.26/00_florence_sam_timing/inputs']:
   for c in CAMERAS:
    for p in (base/'static_0'/c/'color/images').glob('*.png'):self.paths[c,p.name]=p
  cache=D/'cache/http-cache';cache.mkdir(parents=True,exist_ok=True)
  for base in [ROOT/'data/lilocbench-pilot/http-cache',ROOT/'results/21.11.26/03_online_scan/rgb/http-cache']:
   for p in base.glob('*'):
    dest=cache/p.name
    if p.is_file() and p.name!='downloads.json' and not dest.exists():dest.symlink_to(p.resolve())
  self.downloads=Downloads(cache)
 def nearest(self,c,t):
  i=int(np.argmin(abs(self.stamps[c]-t)));return self.members[c][i],float(self.stamps[c][i])
 def get(self,c,t):
  member,stamp=self.nearest(c,t);key=c,Path(member).name
  if key in self.paths:return self.paths[key],stamp
  if self.archive is None:
   url=BASE+'data/data_files_zipped/static_0.zip'
   with urllib.request.urlopen(urllib.request.Request(url,method='HEAD'),timeout=60) as r:size=int(r.headers['Content-Length'])
   self.archive=zipfile.ZipFile(RemoteZip(self.downloads,url,size))
  dest=D/'cache/rgb/static_0'/member;dest.parent.mkdir(parents=True,exist_ok=True)
  if not dest.exists():dest.write_bytes(self.archive.read(member))
  self.paths[key]=dest;return dest,stamp
 def calibration(self,c):
  member=c+'/color/intrinsics.yaml';p=ROOT/'data/lilocbench-pilot/static_0'/member
  if not p.exists():
   self.get(c,float(self.stamps[c][0]));p=D/'cache/rgb/static_0'/member;p.parent.mkdir(parents=True,exist_ok=True)
   if not p.exists():
    if self.archive is None:
     url=BASE+'data/data_files_zipped/static_0.zip'
     with urllib.request.urlopen(urllib.request.Request(url,method='HEAD'),timeout=60) as r:size=int(r.headers['Content-Length'])
     self.archive=zipfile.ZipFile(RemoteZip(self.downloads,url,size))
    p.write_bytes(self.archive.read(member))
  return yaml.safe_load(p.read_text())
class Projection:
 def __init__(self,images):
  a=np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz');self.times=a['times'];self.ranges=a['ranges'];self.laser=read(ROOT/'data/lilocbench-filtered-map/static_0/raw.json')['laser'];folder=ROOT/'data/lilocbench-pilot/static_0';tree=transform_tree(yaml.safe_load((folder/'transformations.yaml').read_text()));self.base=tree('base_link','scan_front_link');self.geometry={c:(tree('base_link',c+'_color_optical_frame'),images.calibration(c)) for c in CAMERAS};self.ot,self.op,_=pose_table(folder/'dingo_velocity_controller/odom.txt')
 def project(self,c,t,regions,masks,anchor):
  tick=time.perf_counter();i=int(np.argmin(abs(self.times+self.laser['scan_time']/2-t)));ranges=self.ranges[i];ext,intr=self.geometry[c];uv,visible=project_scan(ranges,self.times[i],t,self.laser,self.base,ext,intr,self.ot,self.op,.15);px=np.floor(uv[visible]).astype(int);safe=np.where(np.isfinite(ranges),ranges,0);xyz=scan_points(safe,self.laser,self.base);bp,bv=interpolate(self.ot,self.op,self.times[i]+np.arange(len(ranges))*self.laser['time_increment'],.15);ip,iv=interpolate(self.ot,self.op,[anchor],.15);obs=[]
  if iv[0]:
   co=np.cos(bp[:,2]);si=np.sin(bp[:,2]);wx=bp[:,0]+co*xyz[:,0]-si*xyz[:,1];wy=bp[:,1]+si*xyz[:,0]+co*xyz[:,1];dx=wx-ip[0,0];dy=wy-ip[0,1];y=ip[0,2];local=np.column_stack([np.cos(y)*dx+np.sin(y)*dy,-np.sin(y)*dx+np.cos(y)*dy])
   for r,mask in zip(regions,masks):
    if not r['reliable']:continue
    selected=np.zeros(len(ranges),bool);selected[visible]=mask[px[:,1],px[:,0]];selected&=bv;ids=cluster_hits(ranges,selected)
    if not ids:continue
    pos=np.median(local[ids],axis=0)
    if not np.isfinite(pos).all() or np.linalg.norm(local[ids]-pos,axis=1).max()>.5:continue
    obs.append(dict(id=f'{c}-{t:.9f}-{r["id"]}',camera=c,source_timestamp=t,**{'class':r['class']},local_xy=pos.tolist(),hits=len(ids),sam_score=r['sam_score']))
  return obs,float(self.times[i]+self.laser['scan_time']),time.perf_counter()-tick

def run():
 import torch
 from transformers import AutoModelForCausalLM,AutoProcessor
 from llm_object_classifier.box_segmentation import build_predictor,predict_region,near_equal
 from llm_object_classifier.gpu_runtime import validate_boxes,validate_eos,environment
 assert torch.cuda.is_available();torch.manual_seed(42);cfg=read(D/'protocol.json');settings=read(ROOT/'configs/pipeline.json');fc=settings['florence'];images=Images();projection=Projection(images);tick=time.perf_counter();model=AutoModelForCausalLM.from_pretrained(str(ROOT/fc['model_dir']),trust_remote_code=True,local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').cuda().eval();processor=AutoProcessor.from_pretrained(str(ROOT/fc['model_dir']),trust_remote_code=True,local_files_only=True);predictor=build_predictor(settings['segmentation'],ROOT,'cuda');torch.cuda.synchronize();env=environment(torch,model);env['load_s']=time.perf_counter()-tick
 def infer(path):
  torch.cuda.synchronize();tick=time.perf_counter();image=Image.open(path).convert('RGB');inputs=processor(text='<OD>',images=image,return_tensors='pt').to('cuda',torch.float16)
  with torch.inference_mode():ids=model.generate(input_ids=inputs['input_ids'],pixel_values=inputs['pixel_values'],max_new_tokens=fc['max_new_tokens'],num_beams=fc['num_beams'],do_sample=False)
  text=processor.batch_decode(ids,skip_special_tokens=False)[0];parsed=processor.post_process_generation(text,task='<OD>',image_size=image.size);validate_boxes(parsed,'<OD>',image.size);validate_eos(int(ids[0,-1]),model.generation_config.eos_token_id,processor.tokenizer.eos_token_id);assert ids.shape[-1]-1<fc['max_new_tokens'];regions=[]
  for box,label in zip(parsed['<OD>']['bboxes'],parsed['<OD>']['labels']):
   cls=object_class(label)
   if cls not in cfg['query_worker']['fixed_classes'] or any(cls==r['class'] and near_equal(box,r['bbox_xyxy']) for r in regions):continue
   regions.append(dict(id=len(regions),**{'class':cls},label=label,bbox_xyxy=box))
  torch.cuda.synchronize();middle=time.perf_counter();masks=[]
  with torch.inference_mode():
   if regions:predictor.set_image(np.asarray(image))
   for r in regions:
    mask,score=predict_region(predictor,r,(image.height,image.width));r.update(sam_score=score,pixels=int(mask.sum()),reliable=bool(score>=.85 and mask.sum()>=80));masks.append(mask)
  torch.cuda.synchronize();end=time.perf_counter();return regions,masks,text,dict(grounding_s=middle-tick,sam_s=end-middle,total_s=end-tick)
 infer(ROOT/'results/21.11.26/00_florence_sam_timing/inputs/warmup.png');write(D/'query/environment.json',env)
 for mode,hz in [('three_1hz',1),('three_5hz',5)]:
  folder=D/'query'/mode
  if (folder/'runtime.json').exists():continue
  targets=np.arange(projection.times[0],projection.times[-1],1/hz);events=[];frames=[];busy=-np.inf;wall=time.perf_counter();done=0
  for n,target in enumerate(targets):
   path=folder/'detections'/f'{n:05d}.json'
   if path.exists():
    saved=read(path);events.append(saved['event'])
    if saved['event']['status']=='ok':frames.append(saved['frame']);busy=saved['frame']['available_at']
    continue
   if target<busy:
    event=dict(slot=n,target_timestamp=float(target),status='skipped_busy',group_timestamp=None,available_at=None,latency_s=None,objects=0);write(path,dict(event=event));events.append(event);continue
   sources=[(c,*images.get(c,target)) for c in CAMERAS];anchor=max(t for c,p,t in sources);obs=[];native=[];timing=[];scan_ends=[];group_elapsed=0.
   for c,p,t in sources:
    # Persistence and remote RGB fetching are outside the in-memory pipeline.
    regions,masks,text,times=infer(p);objects,scan_end,proj_s=projection.project(c,t,regions,masks,anchor);obs+=objects;scan_ends.append(scan_end);times['projection_s']=proj_s;group_elapsed+=times['total_s']+proj_s;timing.append(dict(camera=c,**times));native.append(dict(camera=c,path=str(p),timestamp=t,image_sha256=digest(p),text=text,regions=regions))
    for r,mask in zip(regions,masks):
     mp=folder/'mask_cache'/f'{n:05d}'/c/f'{r["id"]:03d}.png';mp.parent.mkdir(parents=True,exist_ok=True);Image.fromarray(mask.astype(np.uint8)*255).save(mp);r['mask_path']=str(mp.relative_to(D));r['mask_sha256']=digest(mp)
   available=max(anchor+group_elapsed,max(scan_ends));busy=available;frame=dict(timestamp=float(anchor),available_at=float(available),source_scan_end=max(scan_ends),objects=obs,cameras=CAMERAS,slot=n,image_timestamps={c:t for c,p,t in sources},latency_s=group_elapsed);event=dict(slot=n,target_timestamp=float(target),status='ok',group_timestamp=anchor,available_at=available,latency_s=group_elapsed,objects=len(obs));write(path,dict(event=event,frame=frame,native=native,timing=timing));frames.append(frame);events.append(event);done+=1
   if done==3:write(folder/'smoke.json',dict(passed=True,groups=3,three_cameras=True,causal=True))
   if done%20==0:print(mode,'groups',done,'slot',n,'/',len(targets),'latency',group_elapsed,flush=True)
  write(folder/'fixed-observations.json',frames);csvwrite(folder/'image-events.csv',events);lat=[r['latency_s'] for r in events if r['status']=='ok'];write(folder/'runtime.json',dict(wall_s=time.perf_counter()-wall,slots=len(targets),processed_groups=len(frames),fresh_groups_this_run=done,target_hz=hz,actual_group_hz=len(frames)/(projection.times[-1]-projection.times[0]),median_latency_s=float(np.median(lat)),p95_latency_s=float(np.percentile(lat,95)),all_cameras_sequential=True,new_qwen_calls=0));print(mode,read(folder/'runtime.json'),flush=True)
if __name__=='__main__':run()
