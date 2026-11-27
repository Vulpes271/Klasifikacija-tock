"""Fetch exact public Florence/SAM bytes; verify each model against the laboratory checksum."""
from pathlib import Path
import argparse,json,urllib.request,subprocess,hashlib
ROOT=Path(__file__).resolve().parents[1]
FLORENCE='https://huggingface.co/microsoft/Florence-2-large/resolve/21a599d414c4d928c9032694c424fb94458e3594/'
SAM='https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_small.pt'
LLMS={'qwen3.5:27b-q4_K_M':'64ae5b1d651fb2709d5928ccb8dcfb4bb2cc9c2c8001ac34497e36a6cf905b59','gemma3:27b-it-q4_K_M':'6be2e2ba6843b9255820e2de2cbbe75cfdef0294ac7a531572e654d6e0eefe7d'}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--ollama',action='store_true');p.add_argument('--check-only',action='store_true');a=p.parse_args()
 if a.ollama:
  if not a.check_only:
   for model in LLMS:subprocess.run(['docker','exec','lilocbench-ollama-1','ollama','pull',model],check=True)
  # Full SHA256 is obtained through curl on the internal endpoint; Ollama's table truncates IDs.
  ip=subprocess.check_output(['docker','inspect','lilocbench-ollama-1','--format','{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}'],text=True).strip()
  with urllib.request.urlopen('http://'+ip+':11434/api/tags') as f:models=json.load(f)['models']
  for name,digest in LLMS.items():assert any(m['name']==name and m['digest'].removeprefix('sha256:')==digest for m in models),('Model digest mismatch',name)
  print('Ollama model digests verified');return
 for name,digest in json.loads((ROOT/'repro/models.sha256.json').read_text()).items():
  dest=ROOT/'models'/name
  if not dest.exists() and not a.check_only:
   dest.parent.mkdir(parents=True,exist_ok=True);temp=dest.with_suffix(dest.suffix+'.part');url=FLORENCE+dest.name if name.startswith('florence-2-large/') else SAM
   print('Download',url,flush=True);urllib.request.urlretrieve(url,temp)
   if sha(temp)!=digest:raise ValueError('Public model checksum mismatch: '+name)
   temp.replace(dest)
  assert dest.exists() and sha(dest)==digest,'Missing/changed model: '+name
 print('Florence and SAM checksums verified')
if __name__=='__main__':main()
