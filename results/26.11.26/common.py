"""Shared frozen definitions for the two sequential publication phases."""
from pathlib import Path
import sys,json,csv,hashlib
import numpy as np
D=Path(__file__).resolve().parent;ROOT=D.parents[1];OLD=ROOT/'results/25.11.26';sys.path.insert(0,str(ROOT))
MAPS=['original','front','three','tracked','empty'];METHODS=['baseline','adaptive_lidar','adaptive_objects','adaptive_objects_bonus'];MODES=['front_1hz','three_1hz','three_5hz']
def read(p):return json.loads(Path(p).read_text())
def write(p,v):p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def csvwrite(p,rows):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load_previous(name):
 import importlib.util
 spec=importlib.util.spec_from_file_location('prior_'+name,OLD/(name+'.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
# Canonicalization remains identical to previous published experiment.
object_class=load_previous('common').object_class
