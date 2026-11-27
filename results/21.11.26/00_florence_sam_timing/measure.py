"""Small paired Florence phrase grounding -> shared SAM image backend benchmark."""
import argparse,csv,json,shutil,sys,time
from pathlib import Path
D=Path(__file__).resolve().parent;ROOT=D.parents[2];sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image
from llm_object_classifier.box_segmentation import digest,filter_regions,build_predictor,predict_region,save_preview
from llm_object_classifier.grounding_common import GROUND,freeze,draw
from llm_object_classifier.gpu_runtime import validate_boxes,validate_eos
CAMERAS=['camera_front','camera_left','camera_right'];CLASSES=['chair','table','box']
def read(p):return json.loads(Path(p).read_text())
def write(p,v):p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,indent=2,ensure_ascii=False)+'\n')
def table(p,rows):
    with Path(p).open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def prepare():
    from llm_object_classifier.lilocbench_data import extract_rgb
    assert not (D/'protocol.json').exists(),'Already prepared: reuse existing protocol'
    raw=np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz');gt=raw['gt'];times=raw['times'];room=(gt[:,0]>=5)&(gt[:,0]<=13.8)&(gt[:,1]>=-10.8)&(gt[:,1]<=-5)&raw['has_gt']
    fronts=sorted((ROOT/'results/21.11.26/03_online_scan/rgb/static_0/camera_front/color/images').glob('*.png'));valid=[]
    for p in fronts:
        i=int(np.argmin(abs(times-float(p.stem))))
        if room[i] and abs(times[i]-float(p.stem))<.05:valid.append((p,i))
    index=read(ROOT/'data/lilocbench-pilot/archive-index-static_0.json')
    camera_stamps={c:np.array([float(Path(n).stem) for n in index if n.startswith(c+'/color/images/') and n.endswith('.png')]) for c in CAMERAS[1:]}
    def synchronized(front):
        t=float(front.stem);stamps=[t]+[float(v[np.argmin(abs(v-t))]) for v in camera_stamps.values()]
        return max(stamps)-min(stamps)<=.05
    valid=[(p,i) for p,i in valid if synchronized(p)]
    assert len(valid)>=11
    chosen=[valid[i] for i in np.linspace(0,len(valid)-1,10).round().astype(int)];assert len(set(p for p,_ in chosen))==10
    warmup=next(p for p,_ in valid if p not in [p for p,_ in chosen])
    index=read(ROOT/'data/lilocbench-pilot/archive-index-static_0.json');cache=D/'http-cache';cache.mkdir(exist_ok=True)
    for source in [ROOT/'data/lilocbench-pilot/http-cache',ROOT/'data/lilocbench-reverse-pair-audit/http-cache',ROOT/'results/21.11.26/03_online_scan/rgb/http-cache']:
        for p in source.glob('*'):
            if p.is_file() and p.name!='downloads.json' and not (cache/p.name).exists():(cache/p.name).symlink_to(p.resolve())
    inputs=D/'inputs';samples=[]
    for n,(front,i) in enumerate(chosen):
        frames=[]
        for c in CAMERAS:
            files=[s for s in index if s.startswith(c+'/color/images/') and s.endswith('.png')];name=min(files,key=lambda s:abs(float(Path(s).stem)-float(front.stem)));target=inputs/'static_0'/name
            local=front if c=='camera_front' else ROOT/'data/lilocbench-reverse-pair-audit/static_0'/name
            if local.exists():target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(local,target)
            frames.append(dict(camera=c,path=str(target.relative_to(ROOT)),timestamp=float(Path(name).stem)))
        assert max(f['timestamp'] for f in frames)-min(f['timestamp'] for f in frames)<=.05
        samples.append(dict(sample=n,scan_index=i,scan_timestamp=float(times[i]),frames=frames))
    # extract_rgb writes under inputs; reuse all old immutable blocks via symlinks.
    (inputs/'http-cache').symlink_to(cache)
    for c in CAMERAS[1:]:
        stamps=[s['frames'][CAMERAS.index(c)]['timestamp'] for s in samples];extract_rgb(inputs,'static_0',stamps,camera=c)
    for s in samples:
        for f in s['frames']:f['image_sha256']=digest(ROOT/f['path'])
    w=inputs/'warmup.png';shutil.copyfile(warmup,w)
    cfg=read(ROOT/'configs/pipeline.json');sources=['llm_object_classifier/grounding_common.py','llm_object_classifier/box_segmentation.py','llm_object_classifier/gpu_runtime.py']
    protocol=dict(sequence='static_0',roi=[5.,-10.8,13.8,-5.],samples=samples,maximum_camera_skew_s=.05,classes=CLASSES,grounding_task=GROUND,grounding_calls_per_image=3,prompt='one independent phrase per class: a {class}',class_policy='known movable classes, no Qwen',florence=cfg['florence'],segmentation=cfg['segmentation'],sam_precision='float32 (same as existing box segmentation)',seed=42,mode_order=['front','three'],three_camera_execution='sequential front,left,right on one GPU; no batching or concurrency',warmup=dict(path=str(w.relative_to(ROOT)),image_sha256=digest(w),cycles=1),timing='decoded RGB in RAM -> ground all phrases, parse/validate/filter boxes -> fresh SAM set_image and one predict per region -> full-resolution boolean masks on CPU; CUDA synchronized; excludes decode, load, warmup and file writes',source_sha256={p:digest(ROOT/p) for p in sources},measurement_sha256=digest(Path(__file__)))
    freeze(D/'protocol.json',protocol);print('Prepared 10 triplets; max skew',max(max(f['timestamp'] for f in s['frames'])-min(f['timestamp'] for f in s['frames']) for s in samples),flush=True)

def run():
    import torch
    from transformers import AutoModelForCausalLM,AutoProcessor
    from llm_object_classifier.gpu_runtime import environment
    cfg=read(D/'protocol.json');assert digest(Path(__file__))==cfg['measurement_sha256'];assert not (D/'per_sample.csv').exists(),'Completed measured run must not be repeated'
    for p,h in cfg['source_sha256'].items():assert digest(ROOT/p)==h
    for s in cfg['samples']:
        for f in s['frames']:assert digest(ROOT/f['path'])==f['image_sha256']
    assert torch.cuda.is_available();torch.manual_seed(42);fc=cfg['florence'];start=time.perf_counter()
    model=AutoModelForCausalLM.from_pretrained(str(ROOT/fc['model_dir']),trust_remote_code=True,local_files_only=True,torch_dtype=torch.float16,attn_implementation=fc['attention']).cuda().eval();processor=AutoProcessor.from_pretrained(str(ROOT/fc['model_dir']),trust_remote_code=True,local_files_only=True)
    predictor=build_predictor(cfg['segmentation'],ROOT,'cuda');torch.cuda.synchronize();load_s=time.perf_counter()-start
    env=environment(torch,model);env.update(sam_parameter_dtype=str(next(predictor.model.parameters()).dtype),sam_checkpoint_sha256=digest(ROOT/cfg['segmentation']['checkpoint']),florence_weights_sha256=digest(ROOT/fc['model_dir']/'model.safetensors'),model_load_s=load_s)
    def process(image):
        torch.cuda.synchronize();t0=time.perf_counter();objects=[];calls=[]
        for category in CLASSES:
            prompt=GROUND+'a '+category;inputs=processor(text=prompt,images=image,return_tensors='pt').to('cuda',torch.float16)
            tick=time.perf_counter()
            with torch.inference_mode():ids=model.generate(input_ids=inputs['input_ids'],pixel_values=inputs['pixel_values'],max_new_tokens=fc['max_new_tokens'],num_beams=fc['num_beams'],do_sample=False)
            text=processor.batch_decode(ids,skip_special_tokens=False)[0];parsed=processor.post_process_generation(text,task=GROUND,image_size=image.size);validate_boxes(parsed,GROUND,image.size);assert ids.shape[-1]-1<fc['max_new_tokens'];validate_eos(int(ids[0,-1]),model.generation_config.eos_token_id,processor.tokenizer.eos_token_id)
            for box,label in zip(parsed[GROUND]['bboxes'],parsed[GROUND]['labels']):objects.append(dict(id=len(objects)+1,label=label,bbox_xyxy=box,source_task=GROUND,known_class=category))
            torch.cuda.synchronize();calls.append(dict(category=category,prompt=prompt,content=text,parsed=parsed,inference_decode_s=time.perf_counter()-tick))
        decisions={o['id']:dict(models={'known-movable':dict(classification='movable')}) for o in objects};regions=filter_regions(objects,'A chair. A table. A box.',decisions,cfg['segmentation']['min_iou'],cfg['segmentation']['max_edge_fraction']);torch.cuda.synchronize();t1=time.perf_counter();masks=[]
        with torch.inference_mode():
            # Always encode this image once, including zero-box images.
            predictor.set_image(np.asarray(image))
            for r in regions:
                mask,score=predict_region(predictor,r,(image.height,image.width));masks.append(mask);r.update(sam_score=score,mask_area_pixels=int(mask.sum()))
        torch.cuda.synchronize();t2=time.perf_counter();return dict(grounding_s=t1-t0,segmentation_s=t2-t1,total_s=t2-t0,grounded_boxes=len(objects),objects=len(regions),nonempty_masks=sum(bool(m.any()) for m in masks)),regions,masks,calls
    image=Image.open(ROOT/cfg['warmup']['path']).convert('RGB');start=time.perf_counter();process(image);torch.cuda.synchronize();env['warmup_s']=time.perf_counter()-start;write(D/'environment.json',env)
    allrows=[];samplerows=[];records=[]
    # Decode all inputs before either mode, outside every measured interval.
    images={(s['sample'],f['camera']):Image.open(ROOT/f['path']).convert('RGB') for s in cfg['samples'] for f in s['frames']}
    for mode in cfg['mode_order']:
        for s in cfg['samples']:
            cameras=CAMERAS[:1] if mode=='front' else CAMERAS;torch.cuda.synchronize();begin=time.perf_counter();batch=[]
            for c in cameras:
                result,regions,masks,calls=process(images[(s['sample'],c)]);frame=next(f for f in s['frames'] if f['camera']==c);row=dict(mode=mode,sample=s['sample'],camera=c,image_timestamp=frame['timestamp'],**result);batch.append((row,regions,masks,calls))
            torch.cuda.synchronize();end=time.perf_counter();samplerows.append(dict(mode=mode,sample=s['sample'],cameras=len(cameras),scan_timestamp=s['scan_timestamp'],grounding_s=sum(r[0]['grounding_s'] for r in batch),segmentation_s=sum(r[0]['segmentation_s'] for r in batch),total_s=end-begin,objects=sum(r[0]['objects'] for r in batch),nonempty_masks=sum(r[0]['nonempty_masks'] for r in batch)))
            # Output and previews are outside the sample's measured interval.
            for row,regions,masks,calls in batch:
                allrows.append(row);stem=f"{mode}-{s['sample']:02d}-{row['camera']}";folder=D/'masks'/stem;folder.mkdir(parents=True,exist_ok=True)
                for k,(r,m) in enumerate(zip(regions,masks)):Image.fromarray(m.astype(np.uint8)*255).save(folder/f'{k:03d}.png')
                records.append(dict(**row,regions=regions,grounding_calls=calls))
                if mode=='three' and s['sample']==4:
                    source=ROOT/next(f['path'] for f in s['frames'] if f['camera']==row['camera']);overlay=D/'examples'/f"{row['camera']}-masks.jpg";overlay.parent.mkdir(exist_ok=True)
                    union=np.logical_or.reduce(masks) if masks else np.zeros((images[(s['sample'],row['camera'])].height,images[(s['sample'],row['camera'])].width),bool)
                    save_preview(images[(s['sample'],row['camera'])],union,dict(sources=[dict(llm=decisions_for_preview())]),overlay,model='known-movable');draw(overlay,[dict(id=k+1,label=r['label'],bbox_xyxy=r['bbox_xyxy']) for k,r in enumerate(regions)],overlay)
            print(mode,s['sample'],f"{samplerows[-1]['total_s']:.3f}s",samplerows[-1]['objects'],'objects',flush=True)
    table(D/'per_image.csv',allrows);table(D/'per_sample.csv',samplerows);write(D/'detections.json',records);summarize()

def decisions_for_preview():return dict(models={'known-movable':dict(classification='movable')})
def summarize():
    rows=list(csv.DictReader((D/'per_sample.csv').open()));stats=[]
    for mode in ['front','three']:
        used=[r for r in rows if r['mode']==mode];assert len(used)==10
        stat=dict(mode=mode,samples=10,images=10 if mode=='front' else 30,objects=sum(int(r['objects']) for r in used),nonempty_masks=sum(int(r['nonempty_masks']) for r in used))
        for key in ['grounding_s','segmentation_s','total_s']:
            values=[float(r[key]) for r in used];stat[key+'_median']=float(np.median(values));stat[key+'_p95']=float(np.percentile(values,95))
        stats.append(stat)
    table(D/'summary.csv',stats);write(D/'summary.json',stats)
    cfg=read(D/'protocol.json');env=read(D/'environment.json');lines=[]
    for s in stats:lines.append(f"| {s['mode']} | {s['samples']} / {s['images']} | {s['grounding_s_median']:.3f} / {s['grounding_s_p95']:.3f} | {s['segmentation_s_median']:.3f} / {s['segmentation_s_p95']:.3f} | **{s['total_s_median']:.3f} / {s['total_s_p95']:.3f}** | {s['objects']} / {s['nonempty_masks']} |")
    (D/'README.md').write_text('''# Florence-2 grounding → SAM 2: kratek časovni test

Meritev 23. 11. 2026, `static_0`, ROI `[5.0, -10.8, 13.8, -5.0]` m. Deset enakomerno izbranih vzorcev iz časovnega obiska sobe; pri vsakem najbližje slike vseh treh kamer, največ 50 ms razmika med kamerami. Isti front posnetki se uporabijo v obeh načinih, vsakič s svežo inferenco. Izbor je določen pred meritvami, brez izbora po rezultatu.

Znane premične vrste: **chair, table, box**. Za vsako sliko se izvedejo trije ločeni `<CAPTION_TO_PHRASE_GROUNDING>` klici s frazami `a chair`, `a table`, `a box`. Native okvirji se validirajo in obdelajo z obstoječim `filter_regions`; SAM izdela eno masko na regijo. Ni `<OD>`, generiranja opisov ali Qwen klicev. Število predmetov pomeni vrnjene regije, ne neodvisno potrjenih fizičnih predmetov; grounding lahko vrne okvir tudi za odsoten predmet. Test meri čas in ne ocenjuje pravilnosti razredov ali mask.

Modela sta naložena **enkrat**, nato se enkrat ogreje celotni pipeline na drugi, nemerjeni sliki. Najprej deset front vzorcev, nato deset trojčkov. Tri kamere se obdelujejo **zaporedno na enem GPU**, brez paketnega ali vzporednega izvajanja. Znotraj obeh načinov so fresh tudi SAM image embeddingi. Seme 42, Florence FP16/eager, 3 beams, brez vzorčenja; SAM 2.1 Hiera Small FP32 kot obstoječi image pipeline.

Čas teče od že dekodirane RGB slike v RAM do polnoločljivostnih boolean mask v CPU pomnilniku. Grounding vključuje procesor, tri generacije, razčlenitev, validacijo in združevanje regij. SAM vključuje `set_image` in posamične box-predict klice. CUDA je sinhronizirana na mejah. Skupni čas trojčka je posebej merjen čez vse tri slike; ni P95 posamezne slike pomnožen s tri. Branje/dekodiranje datotek, model load, warmup, zapis PNG/CSV in izris niso vključeni. Pri nič okvirjih je vseeno izveden SAM image encoder. P95 je NumPy percentil z linearno interpolacijo; N=10 je majhen opisni vzorec.

| Način | Vzorci / slike | Grounding mediana / P95 [s] | SAM mediana / P95 [s] | Skupaj mediana / P95 [s] | Regije / neprazne maske |
|---|---:|---:|---:|---:|---:|
'''+ '\n'.join(lines)+f"\n\nGPU: {env['gpu_name']}; torch {env['torch']}; transformers {env['transformers']}. Skupno nalaganje {env['model_load_s']:.3f} s, en warmup cikel {env['warmup_s']:.3f} s (izključeno iz tabele). Meritve so en zaporedni prehod, brez iskanja nastavitev.\n\n"+'''[Posamezne slike in časi](per_image.csv) · [Celotni vzorci in časi trojčkov](per_sample.csv) · [Povzetek CSV](summary.csv) · [Protokol in hashi slik](protocol.json) · [Okolje](environment.json) · [Grounding izhodi in območja mask](detections.json).

Primeri iz istega, vnaprej izbranega vzorca št. 4:

![Front: okvirji in maske](examples/camera_front-masks.jpg)
![Left: okvirji in maske](examples/camera_left-masks.jpg)
![Right: okvirji in maske](examples/camera_right-masks.jpg)

Koda [measure.py](measure.py) uporablja `grounding_common.GROUND`, `freeze`, `draw`, obstoječo Florence konfiguracijo in `gpu_runtime` validacijo ter deljene funkcije `box_segmentation.build_predictor`, `predict_region`, `filter_regions` in `save_preview`. Obstoječi segmentation pipeline uporablja isti deljeni SAM backend. Izvirne slike, lokalni HTTP cache in polnoločljivostne maske ostanejo lokalno, izven commita. Manjkajočih 20 stranskih slik je izluščenih iz istega uradnega `static_0` arhiva; front slike in ZIP indeks so ponovno uporabljeni.

Ponovitev: na novi izhodni lokaciji pripravi isti protokol; za samo obnovo povzetka z obstoječim CSV uporabi `python3 results/21.11.26/00_florence_sam_timing/measure.py --summarize`. GPU izvedba poteka z `--run` v obstoječem `lilocbench-sam2:20261126` vsebniku s CUDA in lokalnimi utežmi, brez omrežja. Zaključenih meritev skripta ne ponovi. Spremembe niso uporabljene v lokalizaciji ali gradnji zemljevida.

LILocBench: Trekel et al., IROS 2025, CC BY-NC-SA 4.0.
''')

if __name__=='__main__':
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument('--prepare',action='store_true');g.add_argument('--run',action='store_true');g.add_argument('--summarize',action='store_true');args=p.parse_args()
    if args.prepare:prepare()
    elif args.run:run()
    else:summarize()
