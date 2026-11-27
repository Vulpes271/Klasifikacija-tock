from pathlib import Path
import sys,json,time
import numpy as np
D=Path(__file__).resolve().parent;ROOT=D.parents[1];sys.path.insert(0,str(ROOT))
from llm_object_classifier.lilocbench_data import extract_rgb
from llm_object_classifier.localization_reverse import Experiment
# Every 1 s over the entire recording; no reference pose is read.
a=np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz');targets=np.arange(float(a['times'][0]),float(a['times'][-1]),1.)
dest=D/'03_online_scan/rgb';dest.mkdir(parents=True,exist_ok=True)
# Share already downloaded immutable ZIP blocks by symlink, write new blocks here.
c=dest/'http-cache';c.mkdir(exist_ok=True)
for p in (ROOT/'data/lilocbench-pilot/http-cache').glob('*'):
 if p.is_file() and p.name!='downloads.json' and not (c/p.name).exists():(c/p.name).symlink_to(p)
start=time.perf_counter();images=extract_rgb(dest,'static_0',targets)
plan=[dict(path=str(p),timestamp=float(p.stem),image_sha256=__import__('hashlib').sha256(p.read_bytes()).hexdigest()) for p in dict.fromkeys(images)]
(D/'03_online_scan/plan.json').write_text(json.dumps(plan,indent=2)+'\n')
vocab=json.loads((D/'02_tracking/movable-vocabulary.json').read_text());text=' '.join(vocab).lower()
# Deterministic vocabulary reduction from stored movable phrases, no new classifier.
words=[word for word in ['box','chair','table','desk','cabinet','shelf','cart','bin','bag','backpack','sofa','couch','plant','bottle','monitor','computer','printer','stool','bench','trolley'] if __import__('re').search(r'\b'+word+r's?\b',text)]
(D/'03_online_scan/categories.json').write_text(json.dumps(words,indent=2)+'\n');(D/'03_online_scan/rgb-runtime.json').write_text(json.dumps(dict(images=len(plan),wall_s=time.perf_counter()-start),indent=2)+'\n');print('Images',len(plan),'categories',words,flush=True)
