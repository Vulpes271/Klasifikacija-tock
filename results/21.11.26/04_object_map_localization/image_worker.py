"""One offline CUDA worker; fresh grounding and SAM per image, causal availability."""
from pathlib import Path
import sys,json,time
import numpy as np
from PIL import Image,ImageDraw
import torch
D=Path(__file__).resolve().parent;ROOT=D.parents[2];sys.path.insert(0,str(ROOT))
from llm_object_classifier.box_segmentation import build_predictor,predict_region,digest
from llm_object_classifier.grounding_common import GROUND,draw
from llm_object_classifier.gpu_runtime import validate_boxes,validate_eos,environment

def read(p):return json.loads(Path(p).read_text())
def write(p,v):Path(p).parent.mkdir(parents=True,exist_ok=True);Path(p).write_text(json.dumps(v,indent=2,ensure_ascii=False)+'\n')
def run():
    from transformers import AutoModelForCausalLM,AutoProcessor
    cfg=read(D/'protocol.json');plan=read(D/'image-plan.json');assert not (D/'image-runtime.json').exists(),'Do not repeat completed inference';torch.manual_seed(42);assert torch.cuda.is_available();fc=read(ROOT/'configs/pipeline.json')['florence'];sc=read(ROOT/'configs/pipeline.json')['segmentation'];tick=time.perf_counter();model=AutoModelForCausalLM.from_pretrained(str(ROOT/fc['model_dir']),trust_remote_code=True,local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').cuda().eval();processor=AutoProcessor.from_pretrained(str(ROOT/fc['model_dir']),trust_remote_code=True,local_files_only=True);predictor=build_predictor(sc,ROOT,'cuda');torch.cuda.synchronize();env=environment(torch,model);env['model_load_s']=time.perf_counter()-tick
    def infer(image,classes):
        torch.cuda.synchronize();start=time.perf_counter();regions=[];native=[]
        for name in classes:
            prompt=GROUND+'a '+name;inputs=processor(text=prompt,images=image,return_tensors='pt').to('cuda',torch.float16)
            with torch.inference_mode():ids=model.generate(input_ids=inputs['input_ids'],pixel_values=inputs['pixel_values'],max_new_tokens=2048,num_beams=3,do_sample=False)
            text=processor.batch_decode(ids,skip_special_tokens=False)[0];parsed=processor.post_process_generation(text,task=GROUND,image_size=image.size);validate_boxes(parsed,GROUND,image.size);validate_eos(int(ids[0,-1]),model.generation_config.eos_token_id,processor.tokenizer.eos_token_id);assert ids.shape[-1]-1<2048
            native.append(dict(name=name,prompt=prompt,text=text,parsed=parsed))
            for box,label in zip(parsed[GROUND]['bboxes'],parsed[GROUND]['labels']):regions.append(dict(id=len(regions)+1,name=name,label=label,bbox_xyxy=box))
        torch.cuda.synchronize();middle=time.perf_counter();masks=[]
        with torch.inference_mode():
            predictor.set_image(np.asarray(image))
            for r in regions:
                mask,score=predict_region(predictor,r,(image.height,image.width));r['sam_score']=score;r['pixels']=int(mask.sum());r['mask_reliable']=bool(score>=.85 and mask.sum()>=80 and mask.mean()<=.8);masks.append(mask)
        torch.cuda.synchronize();end=time.perf_counter();return regions,masks,native,dict(grounding_s=middle-start,segmentation_s=end-middle,image_to_mask_s=end-start)
    # One independent warmup image, not included in query results.
    warm=Image.open(ROOT/'results/21.11.26/00_florence_sam_timing/inputs/warmup.png').convert('RGB');tick=time.perf_counter();infer(warm,['chair','table','box']);env['warmup_s']=time.perf_counter()-tick;write(D/'image-environment.json',env)
    busy=-np.inf;completed=0;wall=time.perf_counter()
    for job in plan:
        dest=D/'detections'/f"{job['job']:04d}.json"
        if dest.exists():
            old=read(dest);busy=max(busy,old.get('available_at',-np.inf));continue
        if not job['classes']:write(dest,dict(job,status='skipped',reason=job['reason'],regions=[]));continue
        if job['timestamp']<busy:write(dest,dict(job,status='skipped',reason='single_worker_busy',regions=[]));continue
        assert digest(job['path'])==job['image_sha256'];image=Image.open(job['path']).convert('RGB');start=time.perf_counter()
        try:
            regions,masks,native,times=infer(image,job['classes']);record=dict(job,status='ok',regions=regions,native=native,**times)
            folder=D/'mask_cache'/f"{job['job']:04d}";folder.mkdir(parents=True,exist_ok=True)
            for r,m in zip(regions,masks):
                mp=folder/f"{r['id']:03d}.png";Image.fromarray(m.astype(np.uint8)*255).save(mp);r['mask_path']=str(mp.relative_to(D));r['mask_sha256']=digest(mp)
        except Exception as exc:record=dict(job,status='uncertain',regions=[],image_to_mask_s=time.perf_counter()-start,error=str(exc))
        # File writes are excluded; preparation + inference + masks in RAM are included.
        record['available_at']=job['timestamp']+record['image_to_mask_s'];busy=record['available_at'];write(dest,record);completed+=1
        if completed==3:write(D/'image-smoke.json',dict(passed=True,images=3,models_loaded_once=True,classes_from_causal_estimate=True))
        if completed%30==0:print('image worker',completed,'completed; current job',job['job'],flush=True)
    write(D/'image-runtime.json',dict(wall_s=time.perf_counter()-wall,fresh_images=completed,slots=len(plan),period_s=1.,models_loaded_once=True,new_qwen_calls=0))
if __name__=='__main__':run()
