"""Reuse full cached Florence OD responses; fresh SAM for fixed-object boxes only."""
from pathlib import Path
import json,sys,time,re
import numpy as np
from PIL import Image
import torch
D=Path(__file__).resolve().parent;ROOT=D.parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(D))
from common import read,write,object_class
from llm_object_classifier.box_segmentation import build_predictor,predict_region,digest,near_equal

def run():
    from transformers import AutoProcessor
    assert not (D/'fixed-mask-runtime.json').exists(),'Completed SAM evidence must not be repeated'
    cfg=read(D/'protocol.json');settings=read(ROOT/'configs/pipeline.json');assert torch.cuda.is_available();torch.manual_seed(42);processor=AutoProcessor.from_pretrained(str(ROOT/settings['florence']['model_dir']),trust_remote_code=True,local_files_only=True);predictor=build_predictor(settings['segmentation'],ROOT,'cuda');image=np.array(Image.open(ROOT/'results/21.11.26/00_florence_sam_timing/inputs/warmup.png').convert('RGB'))
    with torch.inference_mode():predictor.set_image(image);predict_region(predictor,dict(bbox_xyxy=[0,0,image.shape[1]-1,image.shape[0]-1]),image.shape[:2])
    source=ROOT/'results/21.11.26/03_online_scan/detections';completed=0;start=time.perf_counter()
    for p in sorted(source.glob('*.json')):
        saved=read(p);out=D/'cache/fixed-frames'/p.name
        if out.exists():continue
        if saved['status']!='ok':write(out,dict(timestamp=saved['timestamp'],status='unavailable',regions=[]));continue
        image=Image.open(saved['path']).convert('RGB');assert digest(saved['path'])==saved['image_sha256'];torch.cuda.synchronize();tick=time.perf_counter();parsed=processor.post_process_generation(saved['text'],task='<OD>',image_size=image.size)['<OD>'];regions=[]
        for box,label in zip(parsed['bboxes'],parsed['labels']):
            cls=object_class(label)
            if cls not in cfg['fixed_observations']['classes']:continue
            if not (np.isfinite(box).all() and 0<=box[0]<box[2]<=image.width and 0<=box[1]<box[3]<=image.height):continue
            if any(cls==r['class'] and near_equal(box,r['bbox_xyxy']) for r in regions):continue
            regions.append(dict(id=len(regions),**{'class':cls},label=label,bbox_xyxy=box))
        with torch.inference_mode():
            if regions:predictor.set_image(np.array(image))
            for r in regions:
                mask,score=predict_region(predictor,r,(image.height,image.width));dest=D/'mask_cache'/p.stem/f"{r['id']:03d}.png";dest.parent.mkdir(parents=True,exist_ok=True);Image.fromarray(mask.astype(np.uint8)*255).save(dest);r.update(mask_path=str(dest.relative_to(D)),sam_score=score,pixels=int(mask.sum()),reliable=bool(score>=.85 and mask.sum()>=80))
        torch.cuda.synchronize();sam_s=time.perf_counter()-tick;write(out,dict(image_path=saved['path'],timestamp=saved['timestamp'],source_florence_s=saved['detection_s'],sam_and_parse_s=sam_s,available_at=saved['timestamp']+saved['detection_s']+sam_s,regions=regions,status='ok',source_florence_sha256=digest(p)));completed+=1
        if completed==3:write(D/'fixed-mask-smoke.json',dict(passed=True,frames=3,new_florence_calls=0,new_qwen_calls=0))
        if completed%100==0:print('fixed masks',completed,flush=True)
    write(D/'fixed-mask-runtime.json',dict(wall_s=time.perf_counter()-start,frames=completed,new_florence_calls=0,new_qwen_calls=0,gpu=torch.cuda.get_device_name(0),torch=torch.__version__))
if __name__=='__main__':run()
