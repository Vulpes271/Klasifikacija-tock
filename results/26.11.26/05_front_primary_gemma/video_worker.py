"""Run only inside existing CUDA Docker images; no model downloads or Qwen."""
from pathlib import Path
import sys,json,time,hashlib
import numpy as np
from PIL import Image,ImageDraw
import torch
D=Path(__file__).resolve().parent;ROOT=D.parents[2]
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

if __name__=="__main__":tracking("--smoke" in sys.argv)
