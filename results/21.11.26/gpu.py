"""Run only inside existing CUDA Docker images; no model downloads or Qwen."""
from pathlib import Path
import sys,json,time,hashlib
import numpy as np
from PIL import Image,ImageDraw
import torch
D=Path(__file__).resolve().parent;ROOT=D.parents[1]
def read(p):return json.loads(p.read_text())
def write(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,indent=2)+'\n')
def iou(a,b):return float((a&b).sum()/max(1,(a|b).sum()))
def tracking(smoke=False):
    from sam2.build_sam import build_sam2_video_predictor
    assert torch.cuda.is_available();torch.manual_seed(42)
    predictor=build_sam2_video_predictor('configs/sam2.1/sam2.1_hiera_s.yaml',str(ROOT/'models/sam2.1-hiera-small/sam2.1_hiera_small.pt'),device='cuda',apply_postprocessing=False)
    plan=read(D/'02_tracking/plan.json');total=time.perf_counter()
    if smoke:plan=[next(s for s in plan if s['camera']==c) for c in ['camera_front','camera_left','camera_right']]
    for n,s in enumerate(plan):
        dest=D/'02_tracking/predictions'/s['segment']
        if (dest/'audit.json').exists():continue
        start=time.perf_counter();dest.mkdir(parents=True,exist_ok=True);rows=[]
        with torch.inference_mode(),torch.autocast('cuda',dtype=torch.bfloat16):
            state=predictor.init_state(s['video'],offload_video_to_cpu=True,offload_state_to_cpu=False)
            prev={};alive={}
            for seed in s['seeds']:
                m=np.asarray(Image.open(seed['mask']))>0;predictor.add_new_mask(state,0,seed['id'],m);prev[seed['id']]=m;alive[seed['id']]=True
            for fi,ids,logits in predictor.propagate_in_video(state,start_frame_idx=0,max_frame_num_to_track=len(s['frames'])-1):
                image=Image.open(s['frames'][fi]['path']).convert('RGB');overlay=np.asarray(image).copy();labels=[]
                for k,oid in enumerate(ids):
                    m=(logits[k,0]>0).cpu().numpy();old=prev[oid];area=int(m.sum());ratio=area/max(1,int(old.sum()));overlap=iou(m,old)
                    accepted=bool(alive[oid] and area>=80 and .5<=ratio<=2. and overlap>=.25)
                    # Empty/occluded/drifting object stays stopped until a new reliable seed.
                    if not accepted:alive[oid]=False
                    if accepted:
                        file=f'{fi:03d}-{oid:04d}.png';Image.fromarray(m.astype(np.uint8)*255).save(dest/file);prev[oid]=m
                        color=np.array([(oid*67)%200+55,(oid*113)%200+55,(oid*37)%200+55]);overlay[m]=(overlay[m]*.45+color*.55).astype(np.uint8);ys,xs=np.where(m);labels.append((int(xs.min()),int(ys.min()),f'ID {oid}'))
                    else:file=None
                    rows.append(dict(frame_idx=int(fi),id=int(oid),accepted=accepted,mask=file,area=area,area_ratio=ratio,adjacent_iou=overlap,reason='accepted' if accepted else 'stop_until_reliable_seed'))
                if n%35==0:
                    pic=Image.fromarray(overlay);draw=ImageDraw.Draw(pic)
                    for x,y,text in labels:draw.text((x,y),text,fill='yellow',stroke_width=1,stroke_fill='black')
                    pic.save(dest/f'preview-{fi:03d}.jpg')
            predictor.reset_state(state);del state
        torch.cuda.synchronize();write(dest/'audit.json',dict(segment=s['segment'],camera=s['camera'],wall_s=time.perf_counter()-start,frames=rows,new_independent_votes=0))
        if n%20==0:print('tracking',n+1,'/',len(plan),flush=True)
    write(D/'02_tracking'/('gpu-smoke.json' if smoke else 'gpu-runtime.json'),dict(passed=True,wall_s=time.perf_counter()-total,device=torch.cuda.get_device_name(0),torch=torch.__version__,seed=42,clips=len(plan)))

def online(smoke=False):
    from transformers import AutoModelForCausalLM,AutoProcessor
    assert torch.cuda.is_available();torch.manual_seed(42);cfg=read(ROOT/'configs/pipeline.json')['florence'];folder=str(ROOT/'models/florence-2-large');start=time.perf_counter()
    model=AutoModelForCausalLM.from_pretrained(folder,trust_remote_code=True,local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').cuda().eval();processor=AutoProcessor.from_pretrained(folder,trust_remote_code=True,local_files_only=True)
    warmup_s=time.perf_counter()-start;plan=read(D/'03_online_scan/plan.json');words=read(D/'03_online_scan/categories.json');task='<OD>';prompt=task;total=time.perf_counter()
    if smoke:plan=plan[:2]
    busy_until=-float('inf')
    for n,f in enumerate(plan):
        dest=D/'03_online_scan/detections'/f"{n:05d}.json"
        if dest.exists():
            old=read(dest);busy_until=max(busy_until,old.get('available_at',-float('inf')));continue
        if f['timestamp']<busy_until:
            write(dest,dict(**f,status='skipped_busy',boxes=[]));continue
        wait_start=time.perf_counter()
        while not Path(f['path']).exists():
            if time.perf_counter()-wait_start>900:raise RuntimeError('Timed out waiting for RGB download')
            time.sleep(.5)
        f['image_sha256']=hashlib.sha256(Path(f['path']).read_bytes()).hexdigest()
        image=Image.open(f['path']).convert('RGB');torch.cuda.synchronize();start=time.perf_counter();record=dict(**f,prompt=prompt)
        try:
            inputs=processor(text=prompt,images=image,return_tensors='pt').to('cuda',torch.float16)
            with torch.inference_mode():ids=model.generate(input_ids=inputs['input_ids'],pixel_values=inputs['pixel_values'],max_new_tokens=cfg['max_new_tokens'],num_beams=cfg['num_beams'],do_sample=False)
            text=processor.batch_decode(ids,skip_special_tokens=False)[0];parsed=processor.post_process_generation(text,task=task,image_size=image.size)[task]
            valid=ids.shape[-1]-1<cfg['max_new_tokens'] and len(parsed['bboxes'])==len(parsed['labels'])
            boxes=[]
            for b,label in zip(parsed['bboxes'],parsed['labels']):
                if np.isfinite(b).all() and 0<=b[0]<b[2]<=image.width and 0<=b[1]<b[3]<=image.height and any(__import__('re').search(r'\b'+__import__('re').escape(word)+r's?\b',label.lower()) for word in words):boxes.append(dict(box=b,label=label))
            record.update(status='ok' if valid else 'uncertain',boxes=boxes if valid else [],text=text)
        except Exception as exc:record.update(status='uncertain',boxes=[],error=str(exc))
        torch.cuda.synchronize();record['detection_s']=time.perf_counter()-start;record['available_at']=f['timestamp']+record['detection_s'];busy_until=record['available_at'];write(dest,record)
        if n%20==0:print('Florence',n+1,'/',len(plan),'latency',record['detection_s'],flush=True)
    write(D/'03_online_scan'/('gpu-smoke.json' if smoke else 'gpu-runtime.json'),dict(passed=True,wall_s=time.perf_counter()-total,model_load_s=warmup_s,device=torch.cuda.get_device_name(0),torch=torch.__version__,images=len(plan)))

if __name__=='__main__':
    {'tracking':tracking,'online':online}[sys.argv[1]]('--smoke' in sys.argv)
