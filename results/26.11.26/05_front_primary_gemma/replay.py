"""Only two new full replays; cached controls are hash-verified, never overwritten."""
from base import *
import importlib.util,shutil,fcntl,multiprocessing
from concurrent.futures import ProcessPoolExecutor,as_completed

def module():
 spec=importlib.util.spec_from_file_location('unchanged_replay',P/'run.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.D=D;return m

def execute(name,smoke=False):
 dest=D/'new/runs'/f'{name}-adaptive_lidar-none';dest.mkdir(parents=True,exist_ok=True)
 with (dest/'writer.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  if (dest/'complete.json').exists():return read(dest/'complete.json')
  return module().execute('new',name,'adaptive_lidar','none',120 if smoke else None)

def controls():
 for name in ['front','three']:
  source=P/'gemma/runs'/f'{name}-adaptive_lidar-front_1hz';dest=D/'new/runs'/f'{name}-adaptive_lidar-none';dest.mkdir(parents=True,exist_ok=True);meta=read(source/'complete.json');assert meta['map_sha256']==digest(D/'new/maps'/name/'occupancy.npy');assert meta['motion_sha256']==read(D/'protocol.json')['motion_sha256']
  if not (dest/'complete.json').exists():
   shutil.copy(source/'poses.csv',dest/'poses.csv');write(dest/'complete.json',{**meta,'reused':True,'camera_mode':'none','images_used':False,'source_csv_sha256':digest(source/'poses.csv'),'source_commit':'7306a9cda0a7228ff8455d90d72b2400ef8e52a9'})
  assert digest(dest/'poses.csv')==digest(source/'poses.csv')

def main():
 controls()
 for name in ['corrected','corrected_tracking']:print('SMOKE',execute(name,True),flush=True)
 with ProcessPoolExecutor(max_workers=2,mp_context=multiprocessing.get_context('fork')) as pool:
  for f in as_completed([pool.submit(execute,n) for n in ['corrected','corrected_tracking']]):print('COMPLETE',f.result(),flush=True)
if __name__=='__main__':main()
