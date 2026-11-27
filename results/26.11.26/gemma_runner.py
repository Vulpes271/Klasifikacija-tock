"""Concurrent independent signed requests; unchanged per-request sampling/prompts."""
from common import *
import subprocess,time,uuid,os,threading,re,http.client,io
from concurrent.futures import ThreadPoolExecutor,as_completed
from llm_object_classifier.vision_backends import Backend,request
from llm_object_classifier.llm_checks import prepare_position,finish_position,installed_digest
from llm_object_classifier.ollama_runtime import load_model,runner_http
from llm_object_classifier.experiment import options

def run_text(output,run,manifest):
 cfg=run['config']['llm'];ip=subprocess.check_output(['docker','inspect',cfg['container'],'--format','{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}'],text=True).strip();url=cfg['base_url'] if cfg['base_url']!='auto' else f'http://{ip}:11434';spec={**manifest['config']['models'][0],'base_url':url};backend=Backend(spec,cfg['timeout']);metadata=backend.metadata();weight=installed_digest(backend);system=cfg['system_file_text'];opts=options(cfg,dict(temperature=cfg['temperature'],seed=cfg['seed']));pending=[];parallel=int(os.environ.get('GEMMA_PARALLEL','1'));write(output/'model-metadata.json',dict(digest=weight,parallel_independent_requests=parallel,**metadata))
 for frame in manifest['inputs']:
  user=(output/frame['user_prompt']).read_text();path=output/'responses/gemma'/(frame['frame_id']+'.json');row=prepare_position(path,output/frame['frozen'],frame['input_sha256'],spec,weight,system,user,opts,metadata['show'].get('template'))
  if row is not None:pending.append((frame,path,user,row))
 if not pending:return
 if parallel==1:setup=load_model(backend,opts,weight,cfg['container'])
 else:
  loaded=request(backend.url+'/api/generate',dict(model=spec['model'],keep_alive='30m',options=opts),cfg['timeout']);assert not loaded.get('eval_count',0)
  gpu=next(r for r in request(backend.url+'/api/ps')['models'] if r['name']==spec['model']);assert gpu['digest']==weight and gpu['size_vram']>=gpu['size'],'Full GPU allocation required'
  ps=subprocess.check_output(['docker','exec',cfg['container'],'ps','-eo','args='],text=True);runners=[line for line in ps.splitlines() if ('runner' in line or 'llama-server' in line) and '--port' in line];assert len(runners)==1
  port=int(re.search(r'--port[ =]+(\d+)',runners[0]).group(1));assert 1<=port<=65535
  command='exec 3<>/dev/tcp/127.0.0.1/$1; printf "GET /props HTTP/1.1\\r\\nHost: localhost\\r\\nConnection: close\\r\\n\\r\\n" >&3; cat <&3'
  proc=subprocess.run(['docker','exec',cfg['container'],'/bin/bash','-c',command,'--',str(port)],capture_output=True,check=True,timeout=120)
  class Socket:
   def makefile(self,*args,**kwargs):return io.BytesIO(proc.stdout)
  response=http.client.HTTPResponse(Socket());response.begin();assert response.status==200;props=json.loads(response.read());write(output/'environments/native-props.json',props);actual_slots=int(props['total_slots']);per_ctx=int(props['default_generation_settings']['n_ctx']);assert actual_slots==parallel and per_ctx==opts['num_ctx'];assert gpu['context_length'] in [per_ctx,per_ctx*actual_slots]
  setup=dict(load_response=loaded,gpu=gpu,tokenizer_port=port,native_parallel=actual_slots,native_total_ctx=per_ctx*actual_slots,per_request_ctx=per_ctx,generation_performed=False);runner_http(port,'/tokenize',dict(content='',add_special=False),cfg['container'])
 write(output/'environments/llm.json',setup)
 stop=threading.Event()
 def one(args):
  if stop.is_set():return 'cancelled_without_generation'
  frame,path,user,row=args;doc=read(output/frame['frozen']);row.update(model=spec['model'],model_name='gemma',frame_id=frame['frame_id'],seed=cfg['seed'],call_id=uuid.uuid4().hex,generation_attempted=False)
  try:
   if doc['status']!='ok' or not doc['parsed']['objects']:row.update(status='skipped',error='Invalid or empty Florence input')
   else:
    tokens=runner_http(setup['tokenizer_port'],'/tokenize',dict(content=system+'\n'+user,add_special=False),cfg['container'])['tokens'];estimate=len(tokens)+256;row['context_budget_before']=dict(status='estimated_sufficient' if estimate+opts['num_predict']<=opts['num_ctx'] else 'estimated_insufficient',method='native_model_tokenizer_content_plus_256_chat_margin',exact=False,content_tokens=len(tokens),estimated_prompt_tokens=estimate,reserved_output_tokens=opts['num_predict'],num_ctx=opts['num_ctx'])
    if estimate+opts['num_predict']>opts['num_ctx']:row.update(status='skipped',error='Insufficient context; no truncation or retry')
    else:
     row['generation_attempted']=True;row.update(backend.generate(system,user,opts));row['status']='response_received'
     if parallel>1:
      assert row['gpu']['context_length'] in [opts['num_ctx'],opts['num_ctx']*parallel];row['gpu']['server_reported_context_length']=row['gpu']['context_length'];row['gpu']['context_length']=setup['per_request_ctx'];row['gpu']['parallel_context_verified_from_runner_args']=True
     finish_position(row,doc,opts);assert row['signature_check_after']['verified'];assert row['context_budget_after']['status']=='sufficient' and row['context_budget_after']['context_matches_request']
  except Exception as exc:row.update(getattr(exc,'result',{}),status='error',error=str(exc))
  write(path,row)
  if row['status']=='error':stop.set();raise RuntimeError(row['error'])
  return row['status']
 tick=time.perf_counter()
 try:
  with ThreadPoolExecutor(max_workers=parallel) as pool:
   futures=[pool.submit(one,args) for args in pending]
   for n,f in enumerate(as_completed(futures),1):
    f.result()
    if n%20==0:print('GEMMA',n,'/',len(pending),'elapsed_s',round(time.perf_counter()-tick),flush=True)
 finally:backend.unload()
