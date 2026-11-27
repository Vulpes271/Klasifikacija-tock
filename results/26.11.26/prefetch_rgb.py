"""Bounded parallel range extraction; CRC-checked RGB only, no inference."""
from common import *
import urllib.request,zipfile,zlib,struct,time
from concurrent.futures import ThreadPoolExecutor,as_completed
from llm_object_classifier.lilocbench_data import Downloads,RemoteZip,BASE

def run():
 url=BASE+'data/data_files_zipped/static_0.zip';folder=D/'cache/prefetch-http';folder.mkdir(parents=True,exist_ok=True)
 for base in [ROOT/'data/lilocbench-pilot/http-cache',D/'cache/http-cache']:
  for p in base.glob('*'):
   dest=folder/p.name
   if p.is_file() and p.name!='downloads.json' and not dest.exists():dest.symlink_to(p.resolve())
 with urllib.request.urlopen(urllib.request.Request(url,method='HEAD'),timeout=60) as r:size=int(r.headers['Content-Length'])
 with zipfile.ZipFile(RemoteZip(Downloads(folder),url,size)) as archive:infos=[i for i in archive.infolist() if '/color/images/' in i.filename and i.filename.endswith('.png')]
 raw=np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz');times=raw['times'];targets=np.arange(times[0],times[-1],.2);jobs=[]
 for c in ['camera_front','camera_left','camera_right']:
  arr=sorted([i for i in infos if i.filename.startswith(c+'/')],key=lambda i:float(Path(i.filename).stem));stamps=np.array([float(Path(i.filename).stem) for i in arr]);indices=np.searchsorted(stamps,targets);indices=np.clip(indices,1,len(stamps)-1);indices-=abs(stamps[indices-1]-targets)<abs(stamps[indices]-targets)
  for j in np.unique(indices):
   info=arr[j];dest=D/'cache/rgb/static_0'/info.filename;old=ROOT/'results/21.11.26/03_online_scan/rgb/static_0'/info.filename;local=ROOT/'data/lilocbench-pilot/static_0'/info.filename
   if not any(p.exists() for p in [dest,old,local]):jobs.append(info)
 budget=sum(i.compress_size+4096+len(i.filename) for i in jobs);assert budget<6_000_000_000;write(D/'cache/prefetch-plan.json',dict(images=len(jobs),maximum_range_bytes=budget,workers=8));print('PREFETCH',len(jobs),'images; max GB',budget/1e9,flush=True);tick=time.perf_counter()
 def one(info):
  dest=D/'cache/rgb/static_0'/info.filename
  if dest.exists():return 0
  start=info.header_offset;count=min(info.compress_size+4096+len(info.filename),size-start);req=urllib.request.Request(url,headers={'Range':f'bytes={start}-{start+count-1}','User-Agent':'LILocBench-pilot/1.0'})
  with urllib.request.urlopen(req,timeout=90) as r:
   assert r.status==206 and r.headers.get('Content-Range','').startswith(f'bytes {start}-');block=r.read(count+1);assert len(block)==count
  header=struct.unpack('<4s5H3I2H',block[:30]);assert header[0]==b'PK\x03\x04';offset=30+header[-2]+header[-1];compressed=block[offset:offset+info.compress_size];data=zlib.decompress(compressed,-15) if info.compress_type==8 else compressed;assert len(data)==info.file_size and zlib.crc32(data)&0xffffffff==info.CRC;dest.parent.mkdir(parents=True,exist_ok=True);temp=dest.with_suffix('.prefetch-part');temp.write_bytes(data);temp.replace(dest);return len(block)
 total=0
 with ThreadPoolExecutor(max_workers=8) as pool:
  futures=[pool.submit(one,i) for i in jobs]
  for n,f in enumerate(as_completed(futures),1):
   total+=f.result()
   if n%500==0:print('PREFETCH',n,'/',len(jobs),'GB',total/1e9,flush=True)
 write(D/'cache/prefetch-runtime.json',dict(downloaded_bytes=total,images=len(jobs),wall_s=time.perf_counter()-tick,CRC_verified=True))
if __name__=='__main__':run()
