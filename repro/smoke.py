"""120 real raw LiDAR scans through the main adaptive localizer, no model inference."""
from pathlib import Path
import importlib.util,json,sys,shutil
from materialize import materialize,ROOT
materialize()
source=ROOT/'results/26.11.26';dest=ROOT/'verification/smoke';dest.mkdir(parents=True,exist_ok=True)
sys.path[:0]=[str(source),str(ROOT)]
for name in ['protocol.json']:shutil.copyfile(source/name,dest/name)
for phase in ['gemma']:
 shutil.copytree(source/phase/'maps',dest/phase/'maps',dirs_exist_ok=True,symlinks=False)
 shutil.copytree(source/'query',dest/'query',dirs_exist_ok=True)
spec=importlib.util.spec_from_file_location('main_replay',source/'run.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.D=dest
r=m.execute('gemma','three','adaptive_objects_bonus','front_1hz',120)
assert r['scans']==120 and r['query_gt_used'] is False and r['initial_pose_provided'] is False
print(json.dumps(r,indent=2))
