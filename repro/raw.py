"""Explicit dependency-ordered full raw-data workflow in a NEW workspace.

Only --run performs work. The plan is reviewable without GPU or data.
No precomputed inference/mask/HTTP cache is copied into the workspace.
"""
from pathlib import Path
import argparse,subprocess,shutil,os,json
ROOT=Path(__file__).resolve().parents[1]
CPU='lilocbench-cpu:20261126';GPU='lilocbench-sam2:20261126'
# kind, script/module/-c, arguments. CPU subprocesses get their own interpreter/module namespaces.
PLAN=[
 ('data','cpu','repro/prepare_data.py',[]),
 ('full','cpu','-m',['llm_object_classifier.localization_full','--stage','all']),
 ('pilot_original','cpu','-m',['llm_object_classifier.localization_pilot']),
 ('abc','cpu','-m',['llm_object_classifier.localization_comparison']),
 ('classifiers','cpu','-m',['llm_object_classifier.localization_qwen_gemma']),
 ('rates','cpu','-m',['llm_object_classifier.localization_rgb_rate']),
 ('mapping','cpu','-m',['llm_object_classifier.localization_filtered_map','--stage','all']),
 ('reverse','cpu','-m',['llm_object_classifier.localization_reverse','--stage','all']),
 ('short','cpu','maintenance/run_reverse_short.py',[]),
 ('scan','cpu','maintenance/run_scan_to_map.py',['--stage','full']),
 ('tracking','cpu','maintenance/run_sequential_scan_to_map.py',['--stage','full']),
 ('confirmed','cpu','maintenance/run_confirmed_relocalization.py',['--stage','full']),
 ('temporal','cpu','maintenance/run_temporal_cells.py',['--stage','build']),
 ('temporal','cpu','maintenance/run_temporal_cells.py',['--stage','full']),
 ('ablations','cpu','maintenance/run_localization_ablations.py',['--stage','prepare']),
 ('ablations','cpu','maintenance/run_localization_ablations.py',['--stage','full']),
 ('pilot','cpu','results/21.11.26/pilot.py',['prepare']),
 ('pilot','cpu','results/21.11.26/pilot.py',['tracking-plan']),
 ('pilot','gpu','results/21.11.26/gpu.py',['tracking']),
 ('pilot','cpu','results/21.11.26/pilot.py',['tracking-apply']),
 ('pilot','cpu','results/21.11.26/pilot.py',['evaluate','tracked','02_tracking']),
 ('objects','cpu','results/21.11.26/04_object_map_localization/object_map.py',[]),
 ('front_query','cpu','results/21.11.26/fetch_rgb.py',[]),
 ('front_query','gpu','results/21.11.26/gpu.py',['online']),
 ('adaptive','cpu','results/25.11.26/prepare.py',[]),
 ('adaptive','gpu','results/25.11.26/fixed_masks.py',[]),
 ('adaptive','cpu','results/25.11.26/evidence.py',[]),
 ('adaptive_runs','cpu','results/25.11.26/run.py',[]),
 ('adaptive_runs','cpu','results/25.11.26/report.py',[]),
 ('design26','cpu','results/26.11.26/prepare.py',[]),
 ('query26','gpu','results/26.11.26/query_worker.py',[]),
 ('query26','cpu','results/26.11.26/validate_query.py',[]),
 ('qwen26','cpu','-c',["import sys;sys.path.insert(0,'results/26.11.26');from run import *;[execute('qwen',m,s,'front_1hz') for m in MAPS for s in METHODS];[execute('qwen','three','adaptive_objects_bonus',c) for c in MODES[1:]]"]),
 ('qwen26','cpu','results/26.11.26/report.py',['qwen']),
 ('gemma26','cpu','results/26.11.26/phase2.py',[]),
 ('front_primary','cpu','results/26.11.26/05_front_primary_gemma/prepare.py',[]),
 ('front_primary','cpu','results/26.11.26/05_front_primary_gemma/build.py',['basic']),
 ('front_primary','cpu','results/26.11.26/05_front_primary_gemma/tracking.py',['plan']),
 ('front_primary','cpu','results/26.11.26/05_front_primary_gemma/workflow.py',[]),
]

def workspace(dest):
 if dest.exists():raise FileExistsError('Use --resume for an existing raw workspace')
 def ignore(folder,names):return [n for n in names if n in {'.git','__pycache__','models','data','reproduction','verification','.venv'}]
 shutil.copytree(ROOT,dest,ignore=ignore)
 # Keep source files only in dated result directories; preserve the publication gate metadata.
 publication=(ROOT/'results/26.11.26/phase1-publication.json').read_bytes()
 for folder in (dest/'results').iterdir():
  if not folder.is_dir():continue
  for p in sorted(folder.rglob('*'),reverse=True):
   if p.is_file() and p.suffix!='.py':p.unlink()
   elif p.is_symlink():p.unlink()
   elif p.is_dir() and not any(p.iterdir()):p.rmdir()
 (dest/'results/26.11.26/phase1-publication.json').write_bytes(publication)
 # Model weights are verified once, then hard-linked; never copied from inference caches.
 shutil.copytree(ROOT/'models',dest/'models',copy_function=os.link)
 # Warm-up is not an experimental observation or a reused inference.
 warm=dest/'results/21.11.26/00_florence_sam_timing/inputs/warmup.png';warm.parent.mkdir(parents=True,exist_ok=True)
 # A known RGB PNG is supplied with the original 27B frozen input package.
 image=next((dest/'results models/lilocbench/images').glob('*.png'),None)
 if image is None:raise FileNotFoundError('Missing archived warmup PNG')
 shutil.copyfile(image,warm)

def main():
 p=argparse.ArgumentParser();p.add_argument('--run',action='store_true');p.add_argument('--resume',action='store_true');p.add_argument('--only',choices=list(dict.fromkeys(t[0] for t in PLAN)));p.add_argument('--workspace',type=Path,default=ROOT/'reproduction/raw');a=p.parse_args();dest=a.workspace.resolve()
 if a.run:
  # Do not permit accidental mutation of the source checkout.
  assert dest!=ROOT and not ROOT.is_relative_to(dest)
  if not a.resume:workspace(dest)
  elif not dest.is_dir():raise FileNotFoundError(dest)
 for stage,kind,program,args in PLAN:
  if a.only and stage!=a.only:continue
  base=['python',program,*args]
  # Host orchestration needs Python 3.11/3.12 + requirements; nested Docker scripts stay outside CPU containers.
  if kind=='native':command=[os.environ.get('LILOCBENCH_PYTHON','python3'),program,*args]
  else:
   command=['docker','run','--rm','--network','host','-v',f'{dest}:{dest}','-w',str(dest),'-e','LILOCBENCH_FRESH_REPLAY=1','-e','OPENBLAS_NUM_THREADS=1','-e','OMP_NUM_THREADS=1']
   if kind=='gpu':command+=['--gpus','all','--ipc=host']
   else:command+=['-v','/var/run/docker.sock:/var/run/docker.sock']
   command += [GPU if kind=='gpu' else CPU,*base]
  print(stage,':',subprocess.list2cmdline(command),flush=True)
  if a.run:subprocess.run(command,cwd=dest,env={**os.environ,'LILOCBENCH_FRESH_REPLAY':'1'},check=True)
if __name__=='__main__':main()
