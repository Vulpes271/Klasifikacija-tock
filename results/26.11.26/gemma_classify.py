"""Phase two only: exact frozen Florence documents/messages, Gemma replaces Qwen."""
from common import *
import shutil,subprocess,time,copy,os
from llm_object_classifier.pipeline import load_settings
from gemma_runner import run_text
from llm_object_classifier.llm_checks import validate_response,typed_id,make_signature,check_signature,installed_digest
from llm_object_classifier.vision_backends import Backend
from llm_object_classifier.experiment import options

def gate():
 p=D/'phase1-publication.json';assert p.exists(),'First phase must be pushed before any Gemma work';published=read(p)['commit'];from repro.verify import check_manifest;check_manifest(prefixes=['repro/']);return published

def classify():
 first=gate();folder=D/'cache/gemma/classification';folder.mkdir(parents=True,exist_ok=True);cfg=load_settings(ROOT/'configs/pipeline.json');cfg['llm']['selected']='gemma';cfg['llm']['container']=os.environ.get('GEMMA_CONTAINER',cfg['llm']['container']);cfg['llm']['base_url']=os.environ.get('GEMMA_URL',cfg['llm']['base_url']);model=cfg['llm']['alternatives']['gemma'];opts=options(cfg['llm'],{'temperature':cfg['llm']['temperature'],'seed':cfg['llm']['seed']});statuses={c:read(ROOT/f'data/lilocbench-reverse/{c}-status-full.json') for c in ['camera_front','camera_left','camera_right']};frames={r['frame_id']:r for rows in statuses.values() for r in rows};lookup={}
 for base in [ROOT/'data/lilocbench-reverse/models',ROOT/'data/lilocbench-full',ROOT/'data/lilocbench-rgb-rate',ROOT/'results models/lilocbench']:
  for p in base.glob('**/frozen/*.json'):
   if p.stem in frames:lookup.setdefault(p.stem,[]).append(p)
 manifest=dict(config=dict(models=[dict(name='gemma',model=model,backend='ollama',precision='Q4_K_M',require_gpu=True)]),inputs=[]);provenance=[];new=0
 ip=subprocess.check_output(['docker','inspect',cfg['llm']['container'],'--format','{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}'],text=True).strip();backend=Backend({**manifest['config']['models'][0],'base_url':cfg['llm']['base_url'] if cfg['llm']['base_url']!='auto' else f'http://{ip}:11434'},cfg['llm']['timeout']);weight_digest=installed_digest(backend)
 for fid,row in sorted(frames.items()):
  choices=[p for p in lookup.get(fid,[]) if digest(p)==row['frozen_sha256']];assert choices,('Missing exact frozen document',fid);source=None;matched_response=None
  for candidate in choices:
   matches=[p for p in (candidate.parent.parent/'responses').glob(f'*/{fid}.json') if digest(p)==row['response_sha256']]
   if matches:source=candidate;matched_response=matches[0];break
  assert source is not None,('Frozen/response source pair missing',fid)
  doc=read(source);dest=folder/'frozen'/source.name;dest.parent.mkdir(parents=True,exist_ok=True)
  if not dest.exists():shutil.copy(source,dest)
  assert digest(dest)==row['frozen_sha256'];user_source=source.parent.parent/'prompts/users'/f'{fid}.txt';assert user_source.exists();user=user_source.read_text();target=folder/'prompts/users'/f'{fid}.txt';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(user)
  # Confirm exact Qwen prompts/settings, including frames with invalid outcomes.
  raw=read(matched_response);request=raw.get('request') or raw.get('signature',{}).get('payload',{});assert request.get('messages')==[dict(role='system',content=cfg['llm']['system_file_text']),dict(role='user',content=user)];assert request['options']==opts;assert request.get('think') is False and request.get('format')=='json'
  expected=make_signature(doc,digest(source),model,weight_digest,cfg['llm']['system_file_text'],user,opts);output=folder/'responses/gemma'/f'{fid}.json'
  if not output.exists():
   for legacy in [ROOT/'data/lilocbench-qwen-gemma/gemma/responses/gemma'/f'{fid}.json',ROOT/'results models/lilocbench/responses/gemma3-27b-q4'/f'{fid}.json']:
    if legacy.exists() and check_signature(read(legacy),expected,doc,digest(source))['verified']:output.parent.mkdir(parents=True,exist_ok=True);shutil.copy(legacy,output);break
  new+=not output.exists();manifest['inputs'].append(dict(frame_id=fid,frozen=str(dest.relative_to(folder)),input_sha256=digest(dest),user_prompt=str(target.relative_to(folder))));provenance.append(dict(frame_id=fid,florence_sha256=digest(source),qwen_response_sha256=row['response_sha256'],prompt_sha256=digest(user_source),source=str(source.relative_to(ROOT))))
 write(folder/'manifest.json',manifest);write(folder/'run.json',dict(config=cfg));write(D/'gemma/classification-inputs.json',dict(first_phase_published_commit=first,model=model,model_digest=weight_digest,frames=len(frames),new_pending=new,exact_Qwen_messages_and_options=True,inputs=provenance));tick=time.perf_counter();run_text(folder,dict(config=cfg),manifest);labels={};counts=dict(fixed=0,movable=0,uncertain=0);valid=0;comparison=[]
 for f in manifest['inputs']:
  fid=f['frame_id'];doc=read(folder/f['frozen']);raw=read(folder/'responses/gemma'/f'{fid}.json');check=validate_response(raw,doc['parsed']['objects']);valid+=check['schema_valid_response'];decisions={typed_id(v['id']):v for v in check['usable_items']} if check['schema_valid_response'] else {};labels[fid]=dict(valid=check['schema_valid_response'],items=list(decisions.values()),errors=check['errors'],status=raw.get('status'))
  for obj in doc['parsed']['objects']:
   v=decisions.get(typed_id(obj['id']),{});label=v.get('classification','uncertain');counts[label]+=1;comparison.append(dict(frame_id=fid,source_id=obj['id'],name=obj['label'],gemma_label=label,gemma_valid=check['schema_valid_response']))
 write(D/'cache/gemma/labels.json',labels);csvwrite(D/'gemma/classifications.csv',comparison);write(D/'gemma/classification-audit.json',dict(model=model,digest=weight_digest,frames=len(labels),valid_frames=valid,invalid_frames=len(labels)-valid,labels=counts,wall_s=time.perf_counter()-tick,exact_shared_inputs=True,parallel_independent_requests=int(os.environ.get('GEMMA_PARALLEL','1')),new_pending_at_start=new,new_qwen_calls=0,new_florence_calls=0,phase1_commit=first))
 # Reclassify only metadata of existing shared mask groups. Invalid results abstain.
 reports={};outreports={};newstatuses={}
 for c,rows in statuses.items():
  out=[]
  for row in rows:
   r=copy.deepcopy(row);r['classification_valid']=labels[r['frame_id']]['valid'] and bool(r.get('mask_report'))
   if r.get('mask_report'):
    source=Path(r['mask_report'])
    if str(source) not in reports:reports[str(source)]=read(source)
    if str(source) not in outreports:
     report=copy.deepcopy(reports[str(source)]);target=D/'cache/gemma/reports'/f'{hashlib.sha256(str(source).encode()).hexdigest()[:20]}.json'
     for frame in report['frames']:
      decisions={typed_id(v['id']):v for v in labels.get(frame['frame_id'],{}).get('items',[])}
      for region in frame['regions']:
       region['mask_path']=str((source.parent/region['mask_path']).resolve())
       for src in region['sources']:src['llm']['models']['gemma']=decisions.get(typed_id(src['object']['id']),dict(classification='uncertain',reason='invalid or absent classification'))
     write(target,report);outreports[str(source)]=str(target)
    r['mask_report']=outreports[str(source)]
   out.append(r)
  newstatuses[c]=out;write(D/'cache/gemma'/f'{c}-status-full.json',out)
 print('GEMMA CLASSIFICATION COMPLETE',read(D/'gemma/classification-audit.json'),flush=True)
if __name__=='__main__':classify()
