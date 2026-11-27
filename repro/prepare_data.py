"""Download official raw files for all five public sequences, verify immutable source bytes."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from llm_object_classifier.lilocbench_data import prepare_data
from llm_object_classifier.localization_full import load_full_scans
from verify import sha

def main():
 data=ROOT/'data/lilocbench-pilot';pilot=json.loads((ROOT/'configs/lilocbench-pilot.json').read_text());manifest=json.loads((ROOT/'repro/public-data.sha256.json').read_text())
 for seq in ['mapping','static_0','dynamics_0','lt_changes_0','lt_changes_dynamics_0']:
  folder=prepare_data(data,seq,ROOT/pilot['stored_results'])
  for name,digest in manifest.items():
   if name.startswith(seq+'/') and (data/name).exists():assert sha(data/name)==digest,'Public source changed: '+name
  raw=load_full_scans(folder,pilot);dest=ROOT/'data/lilocbench-filtered-map'/seq;dest.mkdir(parents=True,exist_ok=True);np.savez_compressed(dest/'raw.npz',**{k:v for k,v in raw.items() if k not in ['laser','initial','odom_edge_counts']});(dest/'raw.json').write_text(json.dumps({k:raw[k] for k in ['laser','initial','initial_gt_index','odom_edge_counts']},indent=2)+'\n')
  print('Prepared',seq,len(raw['times']),'scans',flush=True)
if __name__=='__main__':main()
