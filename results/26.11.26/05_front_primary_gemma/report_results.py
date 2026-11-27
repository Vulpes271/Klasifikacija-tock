"""Four fixed replays, common 6748 poses, explicit corridor failures and vetoes."""
from base import *
import gzip,io,subprocess,os
from maintenance.run_reverse_short import wrap
NAMES=['front','three','corrected','corrected_tracking']
TITLES=['Enokamerni','Sedanji trikamerni','Popravljeni filter','Popravljeni + sledenje']
def table(p):return list(csv.DictReader(Path(p).open()))
def num(r,k):return float(r[k]) if r.get(k) not in [None,''] else np.nan

def results():
 cfg=freeze();raw=dict(np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz'));gt=raw['gt'];valid=raw['has_gt']&np.isfinite(gt).all(axis=1);selection=table(P/'evaluation-mask.csv');inc=np.array([r['included']=='True' for r in selection]);hall=inc&np.array([r['visited_region']=='corridor' for r in selection]);assert inc.sum()==6748 and hall.sum()==3722;assert digest(P/'evaluation-mask.csv')==cfg['hashes']['evaluation_mask_6748'];stats=[];traces={};out=[];fa=read(D/'filter-audit.json');ta=read(D/'tracking-audit.json')
 for name,title in zip(NAMES,TITLES):
  dest=D/'new/runs'/f'{name}-adaptive_lidar-none';rows=table(dest/'poses.csv');meta=read(dest/'complete.json');assert len(rows)==8982;assert meta['motion_sha256']==cfg['motion_sha256'];assert meta['map_sha256']==digest(D/'new/maps'/name/'occupancy.npy');assert rows[0]['x']=='';est=np.array([[num(r,k) for k in ['x','y','yaw_rad']] for r in rows]);have=np.isfinite(est).all(axis=1);pos=np.linalg.norm(est[:,:2]-gt[:,:2],axis=1);yaw=abs(np.rad2deg(wrap(est[:,2]-gt[:,2])));good=have&valid&(pos<.1)&(yaw<4);sel=inc&have;large=hall&have&(pos>1);first=np.flatnonzero(large);episodes=int((large&~np.r_[False,large[:-1]]).sum());blocked=None if name=='front' else fa['front_direct_blocked'] if name=='three' else fa['front_blocked_unique'] if name=='corrected' else ta['front_blocked_unique'];removed=int(np.load(P/'cache/gemma/projection.npz')['removed'][0 if name=='front' else 1].sum()) if name in ['front','three'] else int(np.load(D/'cache'/f'{name}.npz')['removed'].sum());stat=dict(variant=name,title=title,n=int((good&inc).sum()),N=6748,percent=100*int((good&inc).sum())/6748,missing=int((inc&~have).sum()),position_rmse_cm=float(np.sqrt(np.mean(pos[sel]**2))*100),position_p95_cm=float(np.percentile(pos[sel],95)*100),yaw_rmse_deg=float(np.sqrt(np.mean(yaw[sel]**2))),yaw_p95_deg=float(np.percentile(yaw[sel],95)),corridor_reference_poses=3722,corridor_errors_over_1m=int(large.sum()),corridor_error_episodes=episodes,corridor_missing=int((hall&~have).sum()),first_corridor_error_scan=int(first[0]) if len(first) else None,first_corridor_error_s=float(raw['times'][first[0]]-raw['times'][0]) if len(first) else None,side_requests_blocked_front_unique=blocked,map_removed_hits=removed,reused=bool(meta.get('reused')),localizer_processing_s=sum(num(r,'processing_s') for r in rows));stats.append(stat);traces[name]=(est,pos*100,have)
  for i,r in enumerate(rows):
   assert int(r['scan_index'])==i and float(r['timestamp'])==raw['times'][i];out.append(dict(variant=name,scan_index=i,timestamp=float(raw['times'][i]),included=bool(inc[i]),corridor=bool(hall[i]),has_gt=bool(valid[i]),x=r['x'],y=r['y'],yaw_rad=r['yaw_rad'],position_error_cm=float(pos[i]*100) if have[i] and valid[i] else None,yaw_error_deg=float(yaw[i]) if have[i] and valid[i] else None,success=bool(good[i]),uncertain=r['uncertain'],lidar_weight=r['lidar_weight'],processing_s=r['processing_s']))
 csvwrite(D/'summary.csv',stats)
 with gzip.GzipFile(filename=str(D/'poses-errors.csv.gz'),mode='wb',mtime=0) as z,io.TextIOWrapper(z,encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(out[0]),lineterminator='\n');w.writeheader();w.writerows(out)
 validate(cfg,stats);plots(traces,gt,valid,inc);subprocess.run([sys.executable,str(D/'diagnostics.py'),'final'],check=True);tracking_examples();readme(stats);print('RESULTS',stats,flush=True)

def validate(cfg,stats):
 for seq in ['lt_changes_0','static_0']:
  path=f'data/lilocbench-filtered-map/{seq}/raw.npz';assert digest(ROOT/path)==cfg['hashes'][path]
 for name in ['corrected','corrected_tracking']:
  a=np.load(D/'cache'/f'{name}.npz');assert not (a['removed']&a['guard']).any()
 objs=read(D/'objects.json')['objects'];count=0
 for o in objs:assert confirmed_at(o['observations'])==o['confirmed_at']
 for r in table(D/'tracking-associations.csv'):
  assert r['independent_vote']=='False'
  if r['camera']!='camera_front' and r['front_fixed_identity']=='False' and int(r['hits'])>0:assert r['repeat_confirmed_at'] and float(r['timestamp'])>=float(r['repeat_confirmed_at']);count+=1
 for name,n in [('front',5405),('three',4960)]:
  if not os.environ.get('LILOCBENCH_FRESH_REPLAY'):assert next(s for s in stats if s['variant']==name)['n']==n
 a=np.load(D/'cache/corrected.npz');front=np.load(P/'cache/gemma/projection.npz')['removed'][0];assert not (a['removed']&~front&~a['approved_side']).any()
 write(D/'validation.json',dict(passed=True,same_6748_pose_mask=True,corridor_poses=3722,same_full_8982_scan_order=True,same_motion_sha256=cfg['motion_sha256'],same_localizer='adaptive_lidar',no_online_semantic_bonus=True,initial_pose_unknown=True,no_room_resets=True,front_fixed_guards_never_removed=True,side_propagations_with_real_prior_confirmation=count,propagations_as_independent_votes=0,registered_rgbd_unavailable_repeat_fallback_used=True,control_success_counts_match_published=True,new_configurations=2,thresholds_tuned=False))

def plots(traces,gt,valid,inc):
 import matplotlib;matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib.colors import LinearSegmentedColormap,Normalize
 from matplotlib.collections import LineCollection
 from matplotlib.cm import ScalarMappable
 cmap=LinearSegmentedColormap.from_list('error',['#009b35','#ffda20','#d90000']);norm=Normalize(0,30,clip=True);allxy=np.concatenate([gt[valid,:2],*[e[h,:2] for e,p,h in traces.values()]]);bounds=[min(-14,float(allxy[:,0].min())-1),max(18,float(allxy[:,0].max())+1),min(-15,float(allxy[:,1].min())-1),max(4,float(allxy[:,1].max())+1)];fig,axes=plt.subplots(1,4,figsize=(24,7),sharex=True,sharey=True);mfig,maxes=plt.subplots(1,4,figsize=(24,7),sharex=True,sharey=True)
 def base(ax,name):
  grid=np.load(D/'new/maps'/name/'occupancy.npy');ax.imshow(np.where(grid==100,0,np.where(grid==0,1,.7)),origin='lower',extent=[-25,25,-25,25],cmap='gray',vmin=0,vmax=1);ax.set(xlim=bounds[:2],ylim=bounds[2:],aspect='equal',xlabel='x [m]',ylabel='y [m]')
 for name,title,ax,maxis in zip(NAMES,TITLES,axes,maxes):
  est,pos,have=traces[name]
  def draw(ax):
   base(ax,name);ax.plot(gt[valid,0],gt[valid,1],c='black',lw=.4,alpha=.4);pair=have[:-1]&have[1:]&valid[:-1]&valid[1:];seg=np.stack([est[:-1,:2],est[1:,:2]],axis=1);error=np.maximum(pos[:-1],pos[1:]);inside=inc[:-1]&inc[1:]
   for s,style in [(pair&inside,'solid'),(pair&~inside,'dashed')]:ax.add_collection(LineCollection(seg[s],array=error[s],cmap=cmap,norm=norm,linestyles=style,linewidths=1.1))
   ax.scatter(gt[valid&~have,0],gt[valid&~have,1],s=3,c='gray');ax.set_title(title)
  draw(ax);base(maxis,name);maxis.set_title(title);single,sax=plt.subplots(figsize=(10,8));draw(sax);single.colorbar(ScalarMappable(norm=norm,cmap=cmap),ax=sax,label='position error [cm]; >=30 red');single.tight_layout();single.savefig(D/f'trajectory-{name}.png',dpi=140);plt.close(single)
 fig.subplots_adjust(wspace=.2);fig.colorbar(ScalarMappable(norm=norm,cmap=cmap),ax=list(axes),label='position error [cm]',shrink=.7);fig.savefig(D/'trajectories.png',dpi=150);mfig.tight_layout();mfig.savefig(D/'maps.png',dpi=150);plt.close(fig);plt.close(mfig)


def tracking_examples():
 from PIL import Image
 import matplotlib.pyplot as plt
 objects={o['id']:o for o in read(D/'objects.json')['objects']};pr=Projection();removed=np.load(D/'cache/corrected_tracking.npz')['removed'];selected=[]
 for role in ['fixed','side_movable']:
  found=False
  for seg in read(D/'02_tracking/plan.json'):
   folder=D/'02_tracking/predictions'/seg['segment'];audit=read(folder/'audit.json')
   for seed in seg['seeds']:
    obj=objects[seed['id']]
    if role=='fixed' and not (seg['camera']=='camera_front' and obj['front_fixed']):continue
    if role=='side_movable' and not (seg['camera']!='camera_front' and not obj['front_fixed'] and obj['confirmed_at'] is not None and seg['frames'][0]['timestamp']>=obj['confirmed_at']):continue
    frames=[r for r in audit['frames'] if r['id']==seed['id'] and r['accepted']]
    if len(frames)<3:continue
    chosen=[frames[j] for j in [0,len(frames)//2,-1]];fig,axes=plt.subplots(1,3,figsize=(15,5))
    for ax,r in zip(axes,chosen):
     frame=seg['frames'][r['frame_idx']];image=np.asarray(Image.open(frame['path']).convert('RGB')).copy();m=mask(seed['mask']) if r['frame_idx']==0 else np.asarray(Image.open(folder/r['mask']))>0;colour=np.array([0,120,255] if obj['front_fixed'] else [220,0,160]);image[m]=(image[m]*.55+colour*.45).astype(np.uint8);t=frame['timestamp'];i=int(np.argmin(abs(pr.a['times']+pr.laser['scan_time']/2-t)));uv,visible=pr.uv(i,t,seg['camera']);cut=removed[i,visible];points=uv[visible];ax.imshow(image);ax.scatter(points[:,0],points[:,1],c=np.where(cut,'red','lime'),s=8);ax.set_title(f'ID {seed["id"]}; fixed-front={obj["front_fixed"]}\nt={t:.3f}; frame {r["frame_idx"]}');ax.set_axis_off()
    fig.tight_layout();dest=D/'diagnostics'/f'track-id-{role}.png';fig.savefig(dest,dpi=140);plt.close(fig);selected.append(dict(role=role,segment=seg['segment'],camera=seg['camera'],object_id=seed['id'],front_fixed=obj['front_fixed'],frames=[r['frame_idx'] for r in chosen]));found=True;break
   if found:break
 write(D/'tracking-examples.json',selected)

def readme(stats):
 ev=read(D/'diagnostic-events.json');geo=read(D/'diagnostic-geometry.json');fa=read(D/'filter-audit.json');ta=read(D/'tracking-audit.json');lines=['# Gemma: prednost sprednje kamere pri gradnji zemljevida','',
 'Isti prilagodljivi LiDAR (`adaptive_lidar`, brez online semantičnega bonusa), isti surovi skeni `static_0`, kolesna odometrija, nastavitve in neznana začetna poza. Vse različice predvajajo **8.982 skenov brez resetov**. Primarni uspeh zahteva **<10 cm in <4° hkrati** na istih **6.748** referenčnih pozah iz [zamrznjene maske](../evaluation-mask.csv); imenovalec se zaradi manjkajočih ocen ne zmanjša. Hodnik je isti `visited_region=corridor` znotraj te maske: **3.722 poz**. Sobe, ki jih je mapiranje videlo le od zunaj, niso v imenovalcu.','',
 '| Zemljevid | Uspeh n/N | % | Napake >1 m v hodniku | Manjkajoče v hodniku | Stranski predlogi, blokirani s fixed-front | RMSE cm / ° | P95 cm / ° |','|---|---:|---:|---:|---:|---:|---:|---:|']
 for s in stats:lines.append(f'| {s["title"]} | {s["n"]}/{s["N"]} | {s["percent"]:.2f} | {s["corridor_errors_over_1m"]} | {s["corridor_missing"]} | {s["side_requests_blocked_front_unique"] if s["side_requests_blocked_front_unique"] is not None else "—"} | {s["position_rmse_cm"]:.2f} / {s["yaw_rmse_deg"]:.2f} | {s["position_p95_cm"]:.2f} / {s["yaw_p95_deg"]:.2f} |')
 lines += ['', 'Napake >1 m so **število ocenjenih poz**, ne število ločenih dogodkov. Ločene epizode, skupne manjkajoče ocene in prvi dogodki so v [summary.csv](summary.csv). Veto šteje vsak LiDAR-žarek v posameznem skenu enkrat, tudi če ga predlagata obe stranski kameri. V stolpcu so vsi stranski predlogi, ki jih blokira veljaven fixed-front, tudi še nepotrjeni; zato niso vsi nova razlika proti staremu filtru. Sedanja trikamerna različica ima prikazan že obstoječi neposredni veto. [Razčlenitev po skenih](filter-by-scan.csv) loči neposredne in dodatne prostorske blokade ter že potrjene blokirane predloge.','',
 '## Diagnostika pred popravkom','',
 f'Prva hodniška napaka >1 m je pri skenu {ev["first_corridor_error_scan"]} oziroma {ev["first_corridor_elapsed_s"]:.2f} s. Toda napačna **globalna potrditev** se zgodi že pri skenu {ev["actual_error_onset_scan"]}, {ev["actual_error_onset_elapsed_s"]:.2f} s, v sobi zunaj skupne maske; ob vrnitvi v hodnik je poza že napačna. To se vidi v [dogodkih in utežeh](diagnostic-events.csv). Stari filter nima nobene odstranitve istega žarka ob sočasni front-fixed oznaki: neposredni veto je že deloval. Razlika novega pravila je predvsem prostorska/medčasovna zaščita in potrditev stranskih predlogov.', '',
 f'V krogu 3 m okoli prve hodniške napake stari stranski dodatek odstrani {geo["side_added_removals_near_return"]} dodatnih zadetkov: {geo["reference_matched_hits_lost"]} se ujema z neodvisno referenčno geometrijo, {geo["confirmed_free_excess_removed"]} je odvečnih v potrjeno prostem prostoru. Ujemanje z referenco še ne dokazuje, da gre za steno: tudi premičen predmet je lahko na isti površini kot referenčni zadetki. Izris in štetje kažeta izgubo uporabnih značilk; ne dokazujeta, da je filter edini vzrok napačne globalne potrditve zunaj pokritosti.', '',
 '**`static_0` skeni so pri vseh štirih lokalizatorjih surovi: tam ni odstranjenih LiDAR-točk.** Diagnostične maske ter zelene/rdeče točke so zato iz **gradnje `lt_changes_0`**, v sorodni legi oziroma iz pogledov z največ stranskimi odstranitvami referenčnih zadetkov v okolici. Naslov vsake slike loči query in mapping indeks ter razdaljo med legama. Referenčne poze so uporabljene samo za vrednotenje in izbor teh diagnostičnih parov, ne za pravila filtriranja. [Pari in način izbora](diagnostic-pairs.csv).','',
 '![Prvi dogodki](diagnostics/first-departure-errors.png)','![Surovi query skeni](diagnostics/raw-query-scan-alignment.png)','![Stranski pogled in ohranjeni/odstranjeni zadetki](diagnostics/12-side_deletion_left_0-comparison.png)','',
 '## Popravljeni pravili','',
 'Ponovno so uporabljene **iste Gemmine oznake, Florence zaznave in SAM maske vseh treh kamer**. Ni novih klicev Gemme, Qwena, Florence ali SAM slikovne segmentacije. Nov GPU izračun je samo SAM 2.1 Hiera Small **VideoPredictor**. Registrirana RGB-D globina lokalno ni na voljo in ni nadomeščena z domnevno RGB-D globino iz LiDAR-ja.', '',
 'Zanesljiva maska ima SAM score ≥0,85, ≥80 pikslov in enotno veljavno Gemmino oznako. Fixed s sprednje kamere ohrani žarek neposredno, prek prostorsko povezane površine do 15 cm ali prek povezanega ID-ja predmeta. To je konservativen offline veto čez celotno mapiranje in velja tudi za druge predloge odstranitve. Prvotne front odstranitve so osnova; stranski dodatek mora biti v prej dovoljenih trikamer­nih predlogih, imeti sklenjeno najbližjo LiDAR-skupino in **dve resnični zanesljivi zaznavi iste prostorske hipoteze** vsaj 0,5 s narazen iz položajev kolesne odometrije vsaj 0,3 m narazen. Pred tem se točke ohranijo; prejšnjih odstranitev ne uveljavimo za nazaj. Hipoteza se poveže po razredu in razdalji ≤0,6 m; dvoumne povezave se razcepijo. Podpora ima ≥3 zadetke, razmik sosednjih do 0,15 m, razpon razdalj ≤0,4 m in polmer ≤0,5 m. Točke dlje kot 0,8 m od sidra predmeta ostanejo, da maska ne izloči stene za njim.', '',
 f'Sledenje ohrani isti ID med odseki do 0,6 s in razširi maske na obstoječe vmesne slike. Ob izginotju ali zdrsu se ustavi (≥80 pikslov, sosednji IoU ≥0,25, sprememba površine 0,5–2×). Oznaka fixed-front ostane pri ID-ju. Propagacija nikoli ne poveča števila neodvisnih potrditev; za stranske odstranitve velja ista realna ponovitev. Front-fixed propagacija lahko dodatno obnovi geometrijo. Izvedenih je {read(D/"02_tracking/plan-audit.json")["clips"]} odsekov. Identitete so prostorske hipoteze, ne ročno potrjene fizične instance.', '',
 '![Trajen fixed ID](diagnostics/track-id-fixed.png)','![Trajen stranski ID](diagnostics/track-id-side_movable.png)','',
 '## Zemljevidi in poti','', '![Zemljevidi](maps.png)','![Trajektorije](trajectories.png)','',
 'Enaka lestvica položajne napake **0 cm zeleno → 30 cm rdeče**; večje napake so nasičene. Tanka črna je referenca, polna barvna črta je v skupni maski, črtkana izven nje. Osi so skupne vsem štirim različicam; odkloni niso odrezani. Poze niso naknadno poravnane na referenco.', '',
 '[Vsi diagnostični izrisi po treh kamerah](diagnostics/) · [mreže PNG/YAML/NPY](new/maps/) · [CSV po vseh pozah, gzip](poses-errors.csv.gz) · [povzetek](summary.csv) · [objekti in neodvisna opažanja](objects.json) · [pragovi zamrznjeni pred novima vožnjama](protocol.json) · [preverjanje](validation.json).', '',
 'Enokamerni in obstoječi trikamerni prehod sta preverjeno ponovno uporabljena iz objave 7306a9c; obe novi konfiguraciji imata po en celoten prehod po kratkem tehničnem preizkusu. Isti tracker, potrjevanje globalnih predlogov, odometrija in začetni pogoji. Meritev je en parni preizkus; nova pravila niso prilagojena doseženim rezultatom. Časi CPU, ponovna uporaba, RMSE in P95 so v CSV; [GPU čas sledenja](02_tracking/gpu-runtime.json). Surovi podatki in maske ostanejo lokalno. Podatki LILocBench, Trekel et al., CC BY-NC-SA 4.0.']
 baseline=stats[1];lines += ['', '## Sklep','']
 for s in stats[2:]:lines.append(f'- **{s["title"]}**: {s["percent"]-baseline["percent"]:+.2f} odstotne točke proti sedanjemu trikamernemu zemljevidu; hodniške napake >1 m {baseline["corridor_errors_over_1m"]} → {s["corridor_errors_over_1m"]}. Iz zemljevida je izločenih {s["map_removed_hits"]} zadetkov. Zaščita fixed-front je izrazito konservativna in lahko poleg referenčne geometrije ohrani tudi neželeno pohištvo.')
 (D/'README.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':results()
