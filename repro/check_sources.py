"""Verify public source reachability without downloading multi-GB raw archives or LLM blobs."""
from pathlib import Path
import urllib.request,json,hashlib
ROOT=Path(__file__).resolve().parents[1]
BASE='https://www.ipb.uni-bonn.de/html/projects/localization_benchmark/data/'
checks=[]
for name in ['mapping','static_0','dynamics_0','lt_changes_0','lt_changes_dynamics_0']:
 for url in [BASE+f'data_files_zipped/{name}.zip',BASE+f'gt_poses_public/{name}/gt_poses.txt']:
  with urllib.request.urlopen(urllib.request.Request(url,method='HEAD'),timeout=60) as r:checks.append(dict(url=url,status=r.status,size=r.headers.get('Content-Length')))
for name,tag,digest in [('qwen3.5','27b-q4_K_M','64ae5b1d651fb2709d5928ccb8dcfb4bb2cc9c2c8001ac34497e36a6cf905b59'),('gemma3','27b-it-q4_K_M','6be2e2ba6843b9255820e2de2cbbe75cfdef0294ac7a531572e654d6e0eefe7d')]:
 url=f'https://registry.ollama.ai/v2/library/{name}/manifests/{tag}'
 with urllib.request.urlopen(url,timeout=60) as r:data=r.read()
 actual=hashlib.sha256(data).hexdigest();assert actual==digest,(name,actual,digest);checks.append(dict(url=url,sha256=actual,manifest_matches=True))
out=ROOT/'verification/public-sources.json';out.parent.mkdir(exist_ok=True);out.write_text(json.dumps(dict(passed=True,sources=checks),indent=2)+'\n');print('Public sources verified:',len(checks))
