"""Publish compact native detections; images and binary mask caches stay local."""
from common import *
import gzip

def export():
 dest=D/'query/detections.jsonl.gz';events=[]
 with gzip.open(dest,'wt') as out:
  for p in sorted((OLD/'cache/fixed-frames').glob('*.json')):
   r=read(p);native=read(ROOT/'results/21.11.26/03_online_scan/detections'/p.name);out.write(json.dumps(dict(mode='front_1hz',sam=r,florence=native),ensure_ascii=False)+'\n')
  for mode in MODES[1:]:
   for p in sorted((D/'query'/mode/'detections').glob('*.json')):
    r=read(p);out.write(json.dumps(dict(mode=mode,**r),ensure_ascii=False)+'\n')
 write(D/'query/archive.json',dict(file='detections.jsonl.gz',sha256=digest(dest),format='one native saved inference/event per line; gzip JSONL',masks='full-resolution SAM PNG caches retained locally at paths recorded in detections',images='raw RGB and HTTP cache retained locally',shared_between_classifiers=True))
if __name__=='__main__':export()
