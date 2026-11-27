"""Reuse geometry-only replays only when the entire actual grid is identical."""
from common import *
import shutil
from gemma_classify import gate

def reuse():
 gate()
 if (D/'gemma/reuse-audit.json').exists():return
 records=[]
 for name in MAPS:
  if digest(D/'gemma/maps'/name/'occupancy.npy')!=digest(D/'qwen/maps'/name/'occupancy.npy'):continue
  for method in ['baseline','adaptive_lidar']:
   source=D/'qwen/runs'/f'{name}-{method}-front_1hz';dest=D/'gemma/runs'/source.name;dest.mkdir(parents=True,exist_ok=True)
   if (dest/'complete.json').exists():continue
   meta=read(source/'complete.json');assert meta['map_sha256']==digest(D/'gemma/maps'/name/'occupancy.npy');assert meta['motion_sha256']==read(D/'protocol.json')['motion_sha256'];shutil.copy(source/'poses.csv',dest/'poses.csv');write(dest/'complete.json',{**meta,'phase':'gemma','reused':True,'reuse_source':str(source.relative_to(ROOT)),'semantic_evidence_unused':True,'objects_sha256':digest(D/'gemma/objects.json')});records.append(dict(map=name,method=method,source_csv_sha256=digest(source/'poses.csv')))
 write(D/'gemma/reuse-audit.json',records)
if __name__=='__main__':reuse()
