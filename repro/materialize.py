"""Restore ONLY checksum-verified compact numerical fixtures and public calibration."""
from pathlib import Path
import shutil,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify import ROOT,check_manifest,sha

def materialize():
 check_manifest()
 for seq in ['static_0','lt_changes_0']:
  for source in (ROOT/'repro/fixtures'/seq).iterdir():
   dest=ROOT/'data/lilocbench-filtered-map'/seq/source.name;dest.parent.mkdir(parents=True,exist_ok=True)
   if dest.exists():assert sha(dest)==sha(source),'Refuse to replace different raw input'
   else:shutil.copyfile(source,dest)
 for source in (ROOT/'repro/calibration').rglob('*'):
  if not source.is_file():continue
  dest=ROOT/'data/lilocbench-pilot'/source.relative_to(ROOT/'repro/calibration');dest.parent.mkdir(parents=True,exist_ok=True)
  if dest.exists():assert sha(dest)==sha(source)
  else:shutil.copyfile(source,dest)
 print('Verified fixtures and calibration materialized')
if __name__=='__main__':materialize()
