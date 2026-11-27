"""Run only after first push; every stage resumes only absent computations."""
from common import *
from gemma_classify import gate
import subprocess,os,datetime,time,urllib.request

def stage(name,command):
 write(D/'phase2-progress.json',dict(stage=name,utc=datetime.datetime.now(datetime.timezone.utc).isoformat()));print('STAGE',name,flush=True);subprocess.run(command,check=True)

def main():
 gate();env=os.environ;container='lilocbench-gemma-bonus';env['GEMMA_CONTAINER']=container;env['GEMMA_URL']='http://127.0.0.1:11435';env['GEMMA_PARALLEL']='4';base=str(ROOT);env['OPENBLAS_NUM_THREADS']='1';env['OMP_NUM_THREADS']='1';env['MPLCONFIGDIR']='/tmp/mpl-lilocbench'
 if not (D/'gemma/classification-audit.json').exists():
  stage('gemma_server',['docker','run','--rm','-d','--name',container,'--gpus','all','--network','host','-v','lilocbench_ollama-models:/root/.ollama:ro','-e','OLLAMA_HOST=127.0.0.1:11435','-e','OLLAMA_NUM_PARALLEL=4','-e','OLLAMA_MAX_LOADED_MODELS=1','-e','OLLAMA_CONTEXT_LENGTH=8192','-e','OLLAMA_KEEP_ALIVE=30m','ollama/ollama@sha256:926d40fd6eeeebd346b5c358a63de2a10ec995371cd93dd22f1843200694b1a6','serve'])
  for attempt in range(60):
   try:
    urllib.request.urlopen('http://127.0.0.1:11435/api/tags',timeout=2).close();break
   except OSError:time.sleep(1)
  else:raise RuntimeError('Gemma server did not start')
  try:stage('gemma_classification',[sys.executable,str(D/'gemma_classify.py')])
  finally:subprocess.run(['docker','stop',container],check=False)
 if not (D/'gemma/ray-build-audit.json').exists():stage('gemma_rays_plan',[sys.executable,str(D/'gemma_build.py'),'rays'])
 if not (D/'cache/gemma/tracking/02_tracking/gpu-runtime.json').exists():stage('gemma_tracking',['docker','run','--rm','--gpus','all','--ipc=host','--network','none','-v',base+':'+base,'-w',base,'-e','PYTHONPATH='+str(ROOT),'-e','OPENBLAS_NUM_THREADS=1','-e','OMP_NUM_THREADS=1','lilocbench-sam2:20261126','python','-u',str(D/'gemma_build.py'),'tracking'])
 if not (D/'gemma/map-build-audit.json').exists():stage('gemma_maps_objects',[sys.executable,str(D/'gemma_build.py'),'maps'])
 stage('reuse_identical_geometry',[sys.executable,str(D/'reuse_gemma.py')])
 stage('smoke',[sys.executable,str(D/'run.py'),'gemma','smoke'])
 stage('continuous_replays',[sys.executable,str(D/'run.py'),'gemma','all'])
 stage('gemma_report',[sys.executable,str(D/'report.py'),'gemma'])
 stage('qwen_common_figure_axes',[sys.executable,str(D/'report.py'),'qwen'])
 stage('paired_table',[sys.executable,str(D/'compare.py')])
 write(D/'phase2-progress.json',dict(stage='ready_for_publication',utc=datetime.datetime.now(datetime.timezone.utc).isoformat()));print('PHASE TWO READY',flush=True)
if __name__=='__main__':main()
