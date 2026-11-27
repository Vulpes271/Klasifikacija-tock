"""Independent availability and sequential-camera latency audit, no inference."""
from common import *

def validate():
 audits=[]
 for mode in MODES[1:]:
  busy=-np.inf;groups=0;slots=0;frames=[]
  for p in sorted((D/'query'/mode/'detections').glob('*.json')):
   r=read(p);e=r['event'];slots+=1
   if e['status']=='skipped_busy':assert e['target_timestamp']<busy;continue
   assert e['target_timestamp']>=busy;f=r['frame'];assert len(r['native'])==3 and {n['camera'] for n in r['native']}=={'camera_front','camera_left','camera_right'};elapsed=sum(t['total_s']+t['projection_s'] for t in r['timing']);assert abs(elapsed-f['latency_s'])<1e-9;assert f['available_at']>=f['timestamp']+elapsed-1e-6;assert f['available_at']>=f['source_scan_end'];assert f['timestamp']==max(n['timestamp'] for n in r['native']);assert f['timestamp']>=busy; # actual nearest-image capture may precede its nominal target by camera jitter
   assert all(np.isfinite(o['local_xy']).all() for o in f['objects']);assert all(o['source_timestamp']<=f['available_at'] for o in f['objects']);busy=f['available_at'];frames.append(f);groups+=1
  saved=read(D/'query'/mode/'fixed-observations.json');assert saved==frames;runtime=read(D/'query'/mode/'runtime.json');assert runtime['processed_groups']==groups and runtime['slots']==slots;audits.append(dict(mode=mode,groups=groups,slots=slots,serial_cameras=True,availability_verified=True,no_future_masks=True))
 write(D/'query/validation.json',dict(passed=True,audits=audits));print('QUERY VALIDATION PASSED',flush=True)
if __name__=='__main__':validate()
