"""One public Florence image + SAM mask; no long benchmark inference."""
from pathlib import Path
import json,time
import torch,numpy as np
from PIL import Image
from transformers import AutoModelForCausalLM,AutoProcessor
from sam2.build_sam import build_sam2
from sam2.sam2_image_predictor import SAM2ImagePredictor
ROOT=Path(__file__).resolve().parents[1];torch.manual_seed(42);assert torch.cuda.is_available()
image=Image.open(sorted((ROOT/'results models/lilocbench/images').glob('*'))[0]).convert('RGB');start=time.perf_counter();folder=ROOT/'models/florence-2-large'
m=AutoModelForCausalLM.from_pretrained(str(folder),trust_remote_code=True,local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').cuda().eval();p=AutoProcessor.from_pretrained(str(folder),trust_remote_code=True,local_files_only=True);inputs=p(text='<MORE_DETAILED_CAPTION>',images=image,return_tensors='pt').to('cuda',torch.float16)
with torch.inference_mode():ids=m.generate(input_ids=inputs["input_ids"],pixel_values=inputs["pixel_values"],max_new_tokens=2048,num_beams=3,do_sample=False)
caption=p.batch_decode(ids,skip_special_tokens=False)[0];assert len(caption)>10;del m;torch.cuda.empty_cache()
sam=build_sam2('configs/sam2.1/sam2.1_hiera_s.yaml',str(ROOT/'models/sam2.1-hiera-small/sam2.1_hiera_small.pt'),device='cuda',apply_postprocessing=False);predictor=SAM2ImagePredictor(sam)
with torch.inference_mode(),torch.autocast('cuda',dtype=torch.bfloat16):
 predictor.set_image(np.asarray(image));masks,scores,_=predictor.predict(box=np.array([image.width*.2,image.height*.2,image.width*.8,image.height*.8]),multimask_output=False)
assert masks.shape[-2:]==(image.height,image.width) and np.isfinite(scores).all()
result=dict(passed=True,device=torch.cuda.get_device_name(0),torch=torch.__version__,caption=caption,sam_shape=list(masks.shape),sam_scores=scores.tolist(),wall_s=time.perf_counter()-start,benchmark_inferences=0)
out=ROOT/'verification/vision-smoke.json';out.parent.mkdir(exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
