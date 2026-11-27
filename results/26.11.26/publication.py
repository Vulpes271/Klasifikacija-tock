"""Select only reviewable artifacts; leave raw data and redundant caches local."""
from common import *
import subprocess,os

def select():
 files=[]
 for p in sorted(D.rglob('*')):
  rel=p.relative_to(D)
  if any(x in ['cache','local_cache','runs','mask_cache','__pycache__','detections'] for x in rel.parts):continue
  if not p.is_file() or p.suffix=='.log' or p.name in ['publication-manifest.json','route-inspection.png']:continue
  data=os.readlink(p).encode() if p.is_symlink() else p.read_bytes();files.append(dict(path=str(p.relative_to(ROOT)),bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),symlink=os.readlink(p) if p.is_symlink() else None))
 write(D/'publication-manifest.json',dict(files=files,raw_and_cache_local=True));paths=[r['path'] for r in files]+[str((D/'publication-manifest.json').relative_to(ROOT))];write('/tmp/publish26-paths.json',paths);print('selected',len(paths),'bytes',sum(r['bytes'] for r in files))
if __name__=='__main__':select()
