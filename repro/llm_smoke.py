"""One bounded text classification per exact 27B model on the new Compose server."""
from pathlib import Path
import urllib.request,subprocess,json
ROOT=Path(__file__).resolve().parents[1]
MODELS={'qwen3.5:27b-q4_K_M':'64ae5b1d651fb2709d5928ccb8dcfb4bb2cc9c2c8001ac34497e36a6cf905b59','gemma3:27b-it-q4_K_M':'6be2e2ba6843b9255820e2de2cbbe75cfdef0294ac7a531572e654d6e0eefe7d'}
ip=subprocess.check_output(['docker','inspect','lilocbench-ollama-1','--format','{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}'],text=True).strip();base='http://'+ip+':11434'
def request(path,payload=None):
 req=urllib.request.Request(base+path,data=json.dumps(payload).encode() if payload is not None else None,headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=600) as r:return json.load(r)
results=[]
for name,digest in MODELS.items():
 try:
  response=request('/api/chat',dict(model=name,messages=[dict(role='system',content='Classify the described object as fixed, movable or uncertain. Reply with a JSON object containing only classification.'),dict(role='user',content='A structural concrete wall permanently attached to the building.')],format='json',think=False,stream=False,keep_alive='5m',options=dict(seed=42,temperature=.3,num_ctx=8192,num_predict=64,top_p=.8,top_k=20,presence_penalty=1.5)))
  assert response['done'];label=json.loads(response['message']['content'])['classification'];assert label in ['fixed','movable','uncertain'];loaded=next(m for m in request('/api/ps')['models'] if m['name']==name);assert loaded['digest'].removeprefix('sha256:')==digest;assert loaded['details']['quantization_level']=='Q4_K_M';assert loaded['size_vram']>=.95*loaded['size']
  result=dict(model=name,digest=digest,passed=True,classification=label,loaded_gpu_bytes=loaded['size_vram'],loaded_bytes=loaded['size'],prompt_tokens=response.get('prompt_eval_count'),output_tokens=response.get('eval_count'),total_duration_ns=response.get('total_duration'));results.append(result);print(json.dumps(result),flush=True)
 finally:request('/api/generate',dict(model=name,keep_alive=0))
out=ROOT/'verification/llm-smoke.json';out.parent.mkdir(exist_ok=True);out.write_text(json.dumps(dict(passed=True,benchmark_generations=0,smoke_generations=2,results=results),indent=2)+'\n')
