"""Explicitly separate raw query scans from LT map-building ray removals."""
from base import *
from PIL import Image
from maintenance.run_reverse_short import points,wrap
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt

def query_data():
 a=dict(np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz'));sel=list(csv.DictReader((P/'evaluation-mask.csv').open()));inc=np.array([r['included']=='True' for r in sel]);hall=inc&np.array([r['visited_region']=='corridor' for r in sel]);rows={n:list(csv.DictReader((P/'gemma/runs'/f'{n}-adaptive_lidar-front_1hz/poses.csv').open())) for n in ['front','three']};est={n:np.array([[float(r[k]) if r[k] else np.nan for k in ['x','y','yaw_rad']] for r in rs]) for n,rs in rows.items()};errors={n:np.linalg.norm(e[:,:2]-a['gt'][:,:2],axis=1) for n,e in est.items()};return a,inc,hall,rows,est,errors

def initial():
 cfg=freeze();a,inc,hall,rows,est,errors=query_data();first=int(np.flatnonzero(hall&(errors['three']>1))[0]);onset=int(np.flatnonzero(a['has_gt']&(errors['three']>1))[0]);frontfirst=int(np.flatnonzero(hall&(errors['front']>1))[0]);pr=Projection();eligible=np.flatnonzero(pr.a['has_gt']&np.isfinite(pr.saved['association']).all(axis=1));chosen=[];used=set()
 for event,index in [('actual_error_onset',onset),('corridor_return',first)]:
  for dt in cfg['diagnostic']['query_offsets_s']:
   q=int(np.argmin(abs(a['times']-(a['times'][index]+dt))));delta=pr.a['gt'][eligible,:2]-a['gt'][q,:2];angle=wrap(pr.a['gt'][eligible,2]-a['gt'][q,2]);score=(delta**2).sum(axis=1)+.25*angle**2;order=eligible[np.argsort(score)];i=next(int(j) for j in order if int(j) not in used);used.add(i);chosen.append(dict(event=event,query_scan=q,query_timestamp=float(a['times'][q]),query_elapsed_s=float(a['times'][q]-a['times'][0]),query_error_m=float(errors['three'][q]),query_included=bool(inc[q]),query_corridor=bool(hall[q]),mapping_scan=i,mapping_timestamp=float(pr.a['times'][i]),mapping_distance_m=float(np.linalg.norm(pr.a['gt'][i,:2]-a['gt'][q,:2])),mapping_heading_difference_deg=float(abs(np.rad2deg(wrap(pr.a['gt'][i,2]-a['gt'][q,2]))))))
 csvwrite(D/'diagnostic-pairs.csv',chosen);write(D/'diagnostic-events.json',dict(first_corridor_error_scan=first,first_corridor_elapsed_s=float(a['times'][first]-a['times'][0]),first_corridor_error_m=float(errors['three'][first]),actual_error_onset_scan=onset,actual_error_onset_elapsed_s=float(a['times'][onset]-a['times'][0]),actual_error_onset_in_common_mask=bool(inc[onset]),actual_error_onset_state=rows['three'][onset]['state'],front_first_corridor_error_scan=frontfirst,query_scans_filtered=False,same_beam_front_fixed_violation_in_old_three=int((pr.saved['removed'][1]&((np.load(P/'cache/gemma/temporal/explicit-projection.npz')['flags'][0]&2)>0)).sum())))
 events=[]
 for i in sorted(set(range(max(0,onset-30),onset+31))|set(range(first-30,first+31))):events.append(dict(scan_index=i,elapsed_s=float(a['times'][i]-a['times'][0]),included=bool(inc[i]),corridor=bool(hall[i]),front_error_m=float(errors['front'][i]) if np.isfinite(errors['front'][i]) else None,three_error_m=float(errors['three'][i]) if np.isfinite(errors['three'][i]) else None,state=rows['three'][i]['state'],uncertain=rows['three'][i]['uncertain'],lidar_weight=rows['three'][i]['lidar_weight'],strong_streak=rows['three'][i]['strong_streak']))
 csvwrite(D/'diagnostic-events.csv',events)
 # This local geometric evaluation is never read by the filtering rules.
 labels=np.load(ROOT/'data/lilocbench-temporal-cells/reference-labels.npy');near=np.linalg.norm(pr.points-a['gt'][first,:2],axis=1)<=3;frontkeep=~pr.saved['removed'][0].ravel()[pr.ids];threekeep=~pr.saved['removed'][1].ravel()[pr.ids];extra=frontkeep&~threekeep;write(D/'diagnostic-geometry.json',dict(radius_m=3.,center=a['gt'][first,:2].tolist(),side_added_removals_near_return=int((extra&near).sum()),reference_matched_hits_lost=int((extra&near&(labels==0)).sum()),confirmed_free_excess_removed=int((extra&near&(labels==1)).sum()),unobserved_hits_removed=int((extra&near&(labels==2)).sum()),front_removals_vetoed_by_sides_near_return=int((~frontkeep&threekeep&near).sum())))
 render(pr,chosen,False);plot_queries(a,rows,est,errors,onset,first)
 print('DIAGNOSTIC EVENTS',read(D/'diagnostic-events.json'),flush=True)

def render(pr,chosen,final):
 layers=[('existing_three',pr.saved['removed'][1])]
 if final:layers += [('front_primary',np.load(D/'cache/corrected.npz')['removed']),('front_primary_tracking',np.load(D/'cache/corrected_tracking.npz')['removed'])]
 folder=D/'diagnostics';folder.mkdir(exist_ok=True)
 for k,pair in enumerate(chosen):
  i=pair['mapping_scan'];fig,axes=plt.subplots(len(layers),3,figsize=(16,4*len(layers)),squeeze=False)
  for ci,c in enumerate(CAMERAS):
   t=float(pr.saved['association'][i,ci]);row=pr.lookup[c][t];frame=report(row['mask_report'])[row['frame_id']];path=Path(row['path']);path=path if path.exists() else Path(frame['image_path']);image=np.asarray(Image.open(path).convert('RGB')).copy();overlay=image.copy()
   for r in frame['regions']:
    labels=[s['llm']['models'].get('gemma',{}).get('classification') for s in r['sources']];label=labels[0] if labels and all(x==labels[0] for x in labels) else 'uncertain';colour=np.array({'fixed':[0,120,255],'movable':[235,0,180]}.get(label,[140,140,140]));m=mask(str(Path(row['mask_report']).parent/r['mask_path']));overlay[m]=(overlay[m]*.75+colour*.25).astype(np.uint8)
   uv,visible=pr.uv(i,t,c);ix=np.flatnonzero(visible);u=uv[visible]
   for ax,(name,removed) in zip(axes[:,ci],layers):
    ax.imshow(overlay);cut=removed[i,ix];ax.scatter(u[~cut,0],u[~cut,1],s=9,c='lime',edgecolors='black',linewidths=.15);ax.scatter(u[cut,0],u[cut,1],s=16,c='red',edgecolors='white',linewidths=.2);ax.set(xlim=(0,image.shape[1]),ylim=(image.shape[0],0),title=f'{c} / {name}\nLT scan {i}; kept {int((~cut).sum())}, removed {int(cut.sum())}');ax.set_axis_off()
  fig.suptitle(f"{pair['event']}: static_0 scan {pair['query_scan']} t={pair['query_elapsed_s']:.2f}s; error={pair['query_error_m']:.2f}m\nMASKS / REMOVALS BELOW ARE lt_changes_0 MAP CONSTRUCTION, NOT QUERY FILTERING; pose separation {pair['mapping_distance_m']:.2f}m",fontsize=11);fig.text(.02,.01,'Mask blue=fixed, magenta=movable, gray=uncertain. LiDAR green=retained, red=removed (unique global beam decision).',fontsize=10);fig.tight_layout(rect=[0,.03,1,.91]);fig.savefig(folder/(f'{k:02d}-{pair["event"]}-'+('comparison.png' if final else 'existing.png')),dpi=130);plt.close(fig)

def plot_queries(a,rows,est,errors,onset,first):
 folder=D/'diagnostics';folder.mkdir(exist_ok=True);fig,axes=plt.subplots(2,1,figsize=(13,7));elapsed=a['times']-a['times'][0]
 for ax,index in zip(axes,[onset,first]):
  sel=abs(a['times']-a['times'][index])<=3
  for name in ['front','three']:ax.plot(elapsed[sel],errors[name][sel],label=name)
  ax.axhline(1,c='red',ls='--');ax.axvline(elapsed[index],c='black',ls=':');ax.set(ylabel='position error [m]',xlabel='recording [s]');ax.legend()
 fig.tight_layout();fig.savefig(folder/'first-departure-errors.png',dpi=150);plt.close(fig)
 laser=read(ROOT/'data/lilocbench-filtered-map/static_0/raw.json')['laser'];tree=transform_tree(yaml.safe_load((ROOT/'data/lilocbench-pilot/static_0/transformations.yaml').read_text()));base=tree('base_link','scan_front_link');fig,axes=plt.subplots(1,2,figsize=(15,7))
 for ax,name in zip(axes,['front','three']):
  grid=np.load(P/'gemma/maps'/name/'occupancy.npy');ax.imshow(np.where(grid==100,0,np.where(grid==0,1,.7)),origin='lower',extent=[-25,25,-25,25],cmap='gray',vmin=0,vmax=1)
  for i,colour in [(onset,'orange'),(first,'red')]:
   pts=points(a['ranges'][i],laser,base,a['ranges'].shape[1]);gt=a['gt'][i];e=est[name][i]
   for pose,c,label in [(gt,'lime',f'raw scan at GT {i}'),(e,colour,f'raw scan at estimate {i}')]:
    co,si=np.cos(pose[2]),np.sin(pose[2]);xy=pts@np.array([[co,si],[-si,co]])+pose[:2];ax.scatter(xy[:,0],xy[:,1],c=c,s=2,alpha=.65,label=label)
   ax.plot([gt[0],e[0]],[gt[1],e[1]],c=colour,ls='--')
  ax.set(xlim=(-5,13),ylim=(-9,5),aspect='equal',title=f'{name}; static_0 scans are RAW (0 removed)');ax.legend(fontsize=6)
 fig.tight_layout();fig.savefig(folder/'raw-query-scan-alignment.png',dpi=150);plt.close(fig)

def augment():
 pairs=list(csv.DictReader((D/'diagnostic-pairs.csv').open()))
 if len(pairs)>12:return
 pr=Projection();a,inc,hall,rows,est,errors=query_data();q=read(D/'diagnostic-events.json')['first_corridor_error_scan'];labels=np.load(ROOT/'data/lilocbench-temporal-cells/reference-labels.npy');near=np.linalg.norm(pr.points-a['gt'][q,:2],axis=1)<=3;lost=pr.saved['removed'][1].ravel()[pr.ids]&~pr.saved['removed'][0].ravel()[pr.ids]&near&(labels==0);full=np.zeros(pr.a['ranges'].size,bool);full[pr.ids]=lost;full=full.reshape(pr.a['ranges'].shape);eligible=pr.a['has_gt']&np.isfinite(pr.saved['association']).all(axis=1)
 for r in pairs:r['selection_role']='nearest mapping robot pose';r['local_reference_loss_count']=0
 for ci,c in [(1,'left'),(2,'right')]:
  counts=(full&(pr.saved['decisions'][ci]>0)).sum(axis=1);seen=set();taken=0
  for i in np.argsort(-counts):
   if not eligible[i] or counts[i]==0:continue
   stamp=float(pr.saved['association'][i,ci])
   if stamp in seen:continue
   seen.add(stamp);r=dict(pairs[0]);r.update(event=f'side_deletion_{c}_{taken}',query_scan=q,query_timestamp=float(a['times'][q]),query_elapsed_s=float(a['times'][q]-a['times'][0]),query_error_m=float(errors['three'][q]),query_included=bool(inc[q]),query_corridor=bool(hall[q]),mapping_scan=int(i),mapping_timestamp=float(pr.a['times'][i]),mapping_distance_m=float(np.linalg.norm(pr.a['gt'][i,:2]-a['gt'][q,:2])),mapping_heading_difference_deg=float(abs(np.rad2deg(wrap(pr.a['gt'][i,2]-a['gt'][q,2])))),selection_role='evaluation-only: largest side-added reference-hit loss near first corridor failure',local_reference_loss_count=int(counts[i]));pairs.append(r);taken+=1
   if taken==2:break
 csvwrite(D/'diagnostic-pairs.csv',pairs)
 for r in pairs:
  for key in ['query_scan','mapping_scan']:r[key]=int(r[key])
  for key in ['query_elapsed_s','query_error_m','mapping_distance_m']:r[key]=float(r[key])
 render(pr,pairs,False)

if __name__=='__main__':
 if sys.argv[1]=='initial':initial()
 elif sys.argv[1]=='augment':augment()
 else:
  pairs=list(csv.DictReader((D/'diagnostic-pairs.csv').open()))
  for r in pairs:
   for key in ['query_scan','mapping_scan']:r[key]=int(r[key])
   for key in ['query_elapsed_s','query_error_m','mapping_distance_m']:r[key]=float(r[key])
  render(Projection(),pairs,True)
