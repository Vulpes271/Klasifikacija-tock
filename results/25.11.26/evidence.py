"""Calibrated fixed-object observations in the robot frame, without query GT."""
from pathlib import Path
import sys,time
import numpy as np
from PIL import Image
import yaml
D=Path(__file__).resolve().parent;ROOT=D.parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(D));sys.path.insert(0,str(ROOT/'results/21.11.26/04_object_map_localization'))
from common import *
from object_map import cluster_hits
from llm_object_classifier.localization_pilot import project_scan,scan_points,transform_tree,pose_table,interpolate

def prepare():
    assert not (D/'fixed-observations.json').exists(),'Reuse completed evidence'
    raw=np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz');times=raw['times'];laser=read(ROOT/'data/lilocbench-filtered-map/static_0/raw.json')['laser'];folder=ROOT/'data/lilocbench-pilot/static_0';tree=transform_tree(yaml.safe_load((folder/'transformations.yaml').read_text()));base=tree('base_link','scan_front_link');camera=tree('base_link','camera_front_color_optical_frame');intr=yaml.safe_load((folder/'camera_front/color/intrinsics.yaml').read_text());ot,op,_=pose_table(folder/'dingo_velocity_controller/odom.txt');result=[]
    for p in sorted((D/'cache/fixed-frames').glob('*.json')):
        frame=read(p)
        if frame['status']!='ok':continue
        tick=time.perf_counter();t=frame['timestamp'];i=int(np.argmin(abs(times+laser['scan_time']/2-t)));ranges=raw['ranges'][i];uv,visible=project_scan(ranges,times[i],t,laser,base,camera,intr,ot,op,.15);px=np.floor(uv[visible]).astype(int);safe=np.where(np.isfinite(ranges),ranges,0);xyz=scan_points(safe,laser,base);bp,bv=interpolate(ot,op,times[i]+np.arange(len(ranges))*laser['time_increment'],.15);ip,iv=interpolate(ot,op,[t],.15);obs=[]
        if iv[0]:
            c=np.cos(bp[:,2]);s=np.sin(bp[:,2]);wx=bp[:,0]+c*xyz[:,0]-s*xyz[:,1];wy=bp[:,1]+s*xyz[:,0]+c*xyz[:,1];dx=wx-ip[0,0];dy=wy-ip[0,1];y=ip[0,2];local=np.column_stack([np.cos(y)*dx+np.sin(y)*dy,-np.sin(y)*dx+np.cos(y)*dy])
            for r in sorted(frame['regions'],key=lambda r:-r.get('sam_score',0)):
                if not r['reliable']:continue
                mask=np.asarray(Image.open(D/r['mask_path']))>0;selected=np.zeros(len(ranges),bool);selected[visible]=mask[px[:,1],px[:,0]];selected&=bv;ids=cluster_hits(ranges,selected)
                if not ids:continue
                pos=np.median(local[ids],axis=0)
                if not np.isfinite(pos).all() or np.linalg.norm(local[ids]-pos,axis=1).max()>.5:continue
                if any(o['class']==r['class'] and np.linalg.norm(pos-o['local_xy'])<.4 for o in obs):continue
                obs.append(dict(id=f"{p.stem}-{r['id']}",**{'class':r['class']},local_xy=pos.tolist(),hits=len(ids),sam_score=r['sam_score']))
        processing=time.perf_counter()-tick;available=max(frame['available_at']+processing,float(times[i]+laser['scan_time']));result.append(dict(timestamp=t,available_at=available,source_scan=i,source_scan_end=float(times[i]+laser['scan_time']),projection_s=processing,objects=obs))
    write(D/'fixed-observations.json',result);write(D/'evidence-audit.json',dict(frames=len(result),frames_with_objects=sum(bool(r['objects']) for r in result),frames_with_multiple_objects=sum(len(r['objects'])>=2 for r in result),observations=sum(len(r['objects']) for r in result),query_gt_used=False,new_florence_calls=0,new_qwen_calls=0,availability_includes_florence_sam_projection_and_scan_end=True));print(read(D/'evidence-audit.json'),flush=True)
if __name__=='__main__':prepare()
