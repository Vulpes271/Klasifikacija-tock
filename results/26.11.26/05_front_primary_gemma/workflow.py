"""Resume only missing stages; one writer and one pass per new configuration."""
from base import *
import subprocess,os

def step(stage,cmd):
 write(D/'progress.json',dict(stage=stage));print('STAGE',stage,flush=True);subprocess.run(cmd,check=True)

def main():
 os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1';os.environ['MPLCONFIGDIR']='/tmp/mpl-lilocbench';base=str(ROOT)
 # Neither Gemma, Florence nor SAM image segmentation is run again.
 if not (D/'02_tracking/gpu-runtime.json').exists():
  command=['docker','run','--rm','--gpus','all','--ipc=host','--network','none','-v',base+':'+base,'-w',base,'-e','PYTHONPATH='+str(ROOT),'-e','OPENBLAS_NUM_THREADS=1','-e','OMP_NUM_THREADS=1','lilocbench-sam2:20261126','python','-u',str(D/'tracking.py'),'gpu']
  if not (D/'02_tracking/gpu-smoke.json').exists():step('tracking_smoke',command+['--smoke'])
  step('tracking_full',command)
 if not (D/'map-build-audit.json').exists():step('maps',[sys.executable,str(D/'build.py'),'maps'])
 step('localization',[sys.executable,str(D/'replay.py')])
 step('report',[sys.executable,str(D/'report_results.py')]);write(D/'progress.json',dict(stage='ready_for_publication'))
if __name__=='__main__':main()
