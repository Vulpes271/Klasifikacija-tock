"""Repeat one or all localizers on frozen maps; outputs always go to a separate workspace."""
from pathlib import Path
import argparse,importlib.util,shutil,sys
from materialize import materialize,ROOT

def main():
 p=argparse.ArgumentParser();p.add_argument('--classifier',choices=['qwen','gemma'],default='gemma');p.add_argument('--map',choices=['original','front','three','tracked','empty'],default='front');p.add_argument('--method',choices=['baseline','adaptive_lidar','adaptive_objects','adaptive_objects_bonus'],default='adaptive_lidar');p.add_argument('--camera',choices=['front_1hz','three_1hz','three_5hz'],default='front_1hz');p.add_argument('--all',action='store_true');p.add_argument('--limit',type=int);p.add_argument('--output',type=Path,default=ROOT/'reproduction/replay');a=p.parse_args();materialize();src=ROOT/'results/26.11.26';dst=a.output.resolve();assert not dst.is_relative_to(src)
 dst.mkdir(parents=True,exist_ok=True)
 for name in ['protocol.json']:shutil.copyfile(src/name,dst/name)
 for phase in ([a.classifier] if not a.all else ['qwen','gemma']):shutil.copytree(src/phase/'maps',dst/phase/'maps',dirs_exist_ok=True);shutil.copyfile(src/phase/'objects.json',dst/phase/'objects.json')
 shutil.copytree(src/'query',dst/'query',dirs_exist_ok=True);sys.path[:0]=[str(src),str(ROOT)];spec=importlib.util.spec_from_file_location('replay_main',src/'run.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.D=dst
 tasks=[(a.classifier,a.map,a.method,a.camera)]
 if a.all:
  tasks=[(phase,mp,method,'front_1hz') for phase in ['qwen','gemma'] for mp in m.MAPS for method in m.METHODS]+[(phase,'three','adaptive_objects_bonus',mode) for phase in ['qwen','gemma'] for mode in m.MODES[1:]]
 for task in tasks:print(m.execute(*task,limit=a.limit),flush=True)
if __name__=='__main__':main()
