"""Posthoc evaluation on the one immutable, genuinely visited-room mask."""
from common import *
import gzip,shutil,io,subprocess,os
from maintenance.run_reverse_short import wrap

def table(p):return list(csv.DictReader(Path(p).open()))
def val(r,k):return float(r[k]) if r.get(k) not in ['',None] else np.nan
def frozen_qwen():
 commit=read(D/'phase1-publication.json')['commit'];dest=D/'qwen'
 for name in ['summary.csv','poses-errors.csv.gz','validation.json']:
  from repro.verify import check_manifest
  check_manifest() # canonical publication bytes travel with the new repository
 summary=table(dest/'summary.csv')
 for r in summary:
  for k in ['n','N','missing']:r[k]=int(r[k])
  for k in ['percent','rmse_position_cm','p95_position_cm','rmse_yaw_deg','p95_yaw_deg']:r[k]=float(r[k])
 traces={}
 with gzip.open(dest/'poses-errors.csv.gz','rt') as f:
  for r in csv.DictReader(f):
   key=r['map'],r['method'],r['camera_mode']
   if key not in traces:traces[key]=(np.full((8982,3),np.nan),np.full(8982,np.nan),np.zeros(8982,bool))
   est,pos,finite=traces[key];i=int(r['scan_index']);est[i]=[val(r,k) for k in ['x','y','yaw_rad']];pos[i]=val(r,'position_error_cm');finite[i]=np.isfinite(est[i]).all()
 a=dict(np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz'));valid=a['has_gt']&np.isfinite(a['gt']).all(axis=1);included=np.array([r['included']=='True' for r in table(D/'evaluation-mask.csv')]);plot('qwen',traces,a['gt'],valid,included);readme('qwen',summary);write(dest/'frozen-publication.json',dict(commit=commit,summary_sha256=digest(dest/'summary.csv'),poses_sha256=digest(dest/'poses-errors.csv.gz'),source='immutable first publication; mutable intermediate replays are not used for the paired comparison'));return summary

def report(phase):
 if phase=='qwen' and (D/'phase1-publication.json').exists() and not os.environ.get('LILOCBENCH_FRESH_REPLAY'):return frozen_qwen()
 cfg=read(D/'protocol.json');assert digest(D/'evaluation-mask.csv')==cfg['success']['mask_sha256'];a=dict(np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz'));gt=a['gt'];valid=a['has_gt']&np.isfinite(gt).all(axis=1);selection=table(D/'evaluation-mask.csv');included=np.array([r['included']=='True' for r in selection]);assert included.sum()==6748;dest=D/phase;summary=[];traces={};rowsout=[];audits=[]
 folders=sorted((dest/'runs').glob('*'))
 for folder in folders:
  if not (folder/'complete.json').exists():continue
  name,rest=folder.name.split('-',1);method,mode=rest.rsplit('-',1);rows=table(folder/'poses.csv');assert len(rows)==8982;assert all(int(r['scan_index'])==i and float(r['timestamp'])==float(a['times'][i]) for i,r in enumerate(rows));meta=read(folder/'complete.json');assert meta['map_sha256']==digest(dest/'maps'/name/'occupancy.npy');assert meta['motion_sha256']==cfg['motion_sha256'];est=np.array([[val(r,k) for k in ['x','y','yaw_rad']] for r in rows]);finite=np.isfinite(est).all(axis=1);pos=np.linalg.norm(est[:,:2]-gt[:,:2],axis=1)*100;yaw=np.abs(np.rad2deg(wrap(est[:,2]-gt[:,2])));success=finite&valid&(pos<10)&(yaw<4);choose=included&finite;unknown=np.array([r['uncertain']=='True' for r in rows]);stats=dict(classifier=phase,map=name,method=method,camera_mode=mode,n=int((success&included).sum()),N=int(included.sum()),percent=100*float((success&included).sum()/included.sum()),missing=int((included&~finite).sum()),rmse_position_cm=float(np.sqrt(np.mean(pos[choose]**2))),p95_position_cm=float(np.percentile(pos[choose],95)),rmse_yaw_deg=float(np.sqrt(np.mean(yaw[choose]**2))),p95_yaw_deg=float(np.percentile(yaw[choose],95)),confident_success=int((success&included&~unknown).sum()),bonus_scans=sum(abs(val(r,'lidar_weight')-.3)<1e-9 for r in rows),restored_lidar_scans=sum(abs(val(r,'lidar_weight')-.8)<1e-9 for r in rows),processing_s=sum(val(r,'processing_s') for r in rows),reused=bool(meta.get('reused')));summary.append(stats);traces[name,method,mode]=(est,pos,finite)
  if not meta.get('reused'):
   for i,r in enumerate(rows):
    weight=val(r,'lidar_weight');assert abs(weight+val(r,'odometry_weight')-1)<1e-12
    if method=='adaptive_objects_bonus' and abs(weight-.3)<1e-9:assert r['lidar_strong']=='True' and r['semantic_strong']=='True' and int(r['semantic_matches'])>=2 and int(r['strong_streak'])<5
    if r.get('semantic_source_timestamp') and int(r.get('semantic_matches') or 0)>0:assert float(r['semantic_source_timestamp'])<=float(r['timestamp'])
   audits.append(dict(case=folder.name,scans=len(rows),same_odometry=True,no_resets=True))
  for i,r in enumerate(rows):rowsout.append(dict(classifier=phase,map=name,method=method,camera_mode=mode,scan_index=i,timestamp=r['timestamp'],x=r['x'],y=r['y'],yaw_rad=r['yaw_rad'],included=bool(included[i]),has_gt=bool(valid[i]),position_error_cm=float(pos[i]) if valid[i] and finite[i] else None,yaw_error_deg=float(yaw[i]) if valid[i] and finite[i] else None,success=bool(success[i]),uncertain=r['uncertain'],lidar_weight=r['lidar_weight'],semantic_matches=r['semantic_matches']))
 summary.sort(key=lambda s:(MAPS.index(s['map']),METHODS.index(s['method']),MODES.index(s['camera_mode'])))
 csvwrite(dest/'summary.csv',summary)
 with gzip.GzipFile(filename=str(dest/'poses-errors.csv.gz'),mode='wb',mtime=0) as compressed, io.TextIOWrapper(compressed,encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rowsout[0]),lineterminator='\n');w.writeheader();w.writerows(rowsout)
 write(dest/'validation.json',dict(passed=True,configurations=len(summary),same_evaluation_mask_sha256=digest(D/'evaluation-mask.csv'),N=int(included.sum()),all_continuous_8982_scans=True,new_configuration_audits=audits,query_gt_only_for_evaluation=True,threshold_position_m=.1,threshold_yaw_deg=4.,color_scale_cm=[0,30]));plot(phase,traces,gt,valid,included);readme(phase,summary);print(phase,[(s['map'],s['method'],s['camera_mode'],s['n'],s['N']) for s in summary],flush=True)

def plot(phase,traces,gt,valid,included):
 import matplotlib;matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib.colors import LinearSegmentedColormap,Normalize
 from matplotlib.collections import LineCollection
 from matplotlib.cm import ScalarMappable
 cmap=LinearSegmentedColormap.from_list('error',['#009b35','#ffda20','#d90000']);norm=Normalize(0,30,clip=True);dest=D/phase;fig,axes=plt.subplots(1,5,figsize=(22,6),sharex=True,sharey=True)
 # One extent includes all estimates for both phases, including large drifts.
 xy=[gt[valid,:2]]
 for p in ['qwen','gemma']:
  archive=D/p/'poses-errors.csv.gz'
  if not archive.exists():continue
  with gzip.open(archive,'rt') as f:
   arr=np.array([[val(r,'x'),val(r,'y')] for r in csv.DictReader(f)]);xy.append(arr[np.isfinite(arr).all(axis=1)])
 xy=np.concatenate(xy);bounds=[min(-14,float(xy[:,0].min())-1),max(18,float(xy[:,0].max())+1),min(-15,float(xy[:,1].min())-1),max(4,float(xy[:,1].max())+1)]
 def base(ax,name):
  grid=np.load(dest/'maps'/name/'occupancy.npy');ax.imshow(np.where(grid==100,0,np.where(grid==0,1,.7)),origin='lower',extent=[-25,25,-25,25],cmap='gray',vmin=0,vmax=1);ax.set(xlim=bounds[:2],ylim=bounds[2:],aspect='equal',xlabel='x [m]',ylabel='y [m]')
 for ax,name in zip(axes,MAPS):base(ax,name);ax.set_title(name)
 fig.tight_layout();fig.savefig(dest/'maps.png',dpi=150);plt.close(fig)
 figures=dest/'trajectories';figures.mkdir(exist_ok=True)
 main=[(m,s,'front_1hz') for s in METHODS for m in MAPS];fig,axes=plt.subplots(4,5,figsize=(24,18),sharex=True,sharey=True)
 for key,(est,pos,finite) in traces.items():
  name,method,mode=key
  def draw(ax):
   base(ax,name);ax.plot(gt[valid,0],gt[valid,1],c='black',lw=.4,alpha=.4);pair=valid[:-1]&valid[1:]&finite[:-1]&finite[1:];segs=np.stack([est[:-1,:2],est[1:,:2]],axis=1);err=np.maximum(pos[:-1],pos[1:]);sel=included[:-1]&included[1:]
   for mask,style in [(pair&sel,'solid'),(pair&~sel,'dashed')]:ax.add_collection(LineCollection(segs[mask],cmap=cmap,norm=norm,array=err[mask],linewidths=1.1,linestyles=style))
   missing=valid&~finite;ax.scatter(gt[missing,0],gt[missing,1],c='gray',s=2);ax.set_title(f'{phase}: {name} / {method} / {mode}',fontsize=8)
  if key in main:draw(axes[METHODS.index(method),MAPS.index(name)])
  single,ax=plt.subplots(figsize=(10,8));draw(ax);single.colorbar(ScalarMappable(norm=norm,cmap=cmap),ax=ax,label='position error [cm]; >=30 red');single.tight_layout();single.savefig(figures/f'{name}-{method}-{mode}.png',dpi=140);plt.close(single)
 fig.colorbar(ScalarMappable(norm=norm,cmap=cmap),ax=list(axes.flat),label='position error [cm]',shrink=.65);fig.subplots_adjust(wspace=.2,hspace=.22);fig.savefig(dest/'trajectories.png',dpi=150);plt.close(fig)
 # Object hypotheses are surface-supported clusters, not certified identities.
 objs=read(dest/'objects.json')['objects'];fig,ax=plt.subplots(figsize=(13,9));base(ax,'three')
 for label,color in [('fixed','royalblue'),('movable','orangered'),('uncertain','purple')]:
  os=[o for o in objs if o['permanence']==label and o['position_reliable']];ax.scatter([o['position']['x'] for o in os],[o['position']['y'] for o in os],s=9,c=color,label=label,alpha=.65)
 ax.legend();fig.tight_layout();fig.savefig(dest/'map-objects.png',dpi=150);plt.close(fig)

def readme(phase,summary):
 dest=D/phase;lines=[f'# {phase.capitalize()}: adaptive_objects_bonus','', '[Skupni zamrznjeni protokol](../protocol.json) · [maska po pozah](../evaluation-mask.csv) · [maska in obe referenčni poti](../evaluation-mask.png).','',
 'Celotna vožnja `static_0`: 8.982 skenov, isto zaporedje, kolesna odometrija in neznana začetna poza, brez ponovne inicializacije. Referenca ni vhod lokalizatorja. Primarni imenovalec je **6.748** istih referenčnih poz v skupno znani geometriji ter hodniku/sobah, v katere je robot dejansko zapeljal pri mapiranju `lt_changes_0` in pri testu. Meje prostorov so določene iz tlorisa in referenčnih poti pred izračunom novih uspešnosti. Sobe, opažene samo od zunaj, niso vključene. Maska je konzervativna, ročno opisana s pravokotniki v protokolu; ni trditev o samodejni segmentaciji sob. Iz prejšnjih 7.550 poz je izločenih 802. Ista maska in pragovi veljajo za Qwen in Gemmo. Manjkajoča ocena je neuspeh; RMSE/P95 veljata za razpoložljive ocene.','',
 '**Bonus:** močne LiDAR-podpore štejejo v isto zaporedje kot pri adaptive_lidar, tudi med potrjevanjem predloga; samo sprejet popravek sme premakniti pozo. Pet zaporednih močnih ujemanj čez vsaj 0,20 s dvigne utež na 0,8 brez zahteve po predmetih. Pred tem je utež 0,1; samo sprejet močan popravek in prostorsko ujemanje vsaj dveh zanesljivih fixed predmetov jo dvigneta na 0,3. Zavrnjen popravek uporablja samo odometrijo. Ob neznanem začetku prva globalno potrjena LiDAR poza vzpostavi koordinatni sistem; odometrijski izvor se ne obravnava kot znana globalna poza. [Dva regresijska testa](../test_bonus.py).','',
 'Stare metode ostanejo nespremenjene. Na vseh petih mrežah so primerjane štiri metode; semantični metodi uporabljata sprednjo kamero pri 1 Hz, baseline in adaptive_lidar pa slik ne uporabljata; dodatno je bonus na trikamerni mreži primerjan s tremi zaporednimi kamerami pri 1 in 5 Hz. Sveže native Florence `<OD>` zaznave, SAM 2.1 in kalibrirane LiDAR-skupine uporabljajo iste štiri vrste kot prej (door/window/radiator/cabinet). Predmeti so prostorske hipoteze površin, združene po razredu in bližini; niso ročno potrjene fizične identitete. Šibka semantika ne preprečuje okrevanja LiDAR-ja.','',
 '| Mreža | Lokalizator | Kamere | Uspeh n/N | % | Manjkajoče | RMSE cm / ° | P95 cm / ° |','|---|---|---|---:|---:|---:|---:|---:|']
 for s in summary:lines.append(f'| {s["map"]} | {s["method"]} | {s["camera_mode"]} | {s["n"]}/{s["N"]} | {s["percent"]:.2f} | {s["missing"]} | {s["rmse_position_cm"]:.2f} / {s["rmse_yaw_deg"]:.2f} | {s["p95_position_cm"]:.2f} / {s["p95_yaw_deg"]:.2f} |')
 lines+=['','Uspeh: položaj **<10 cm in zasuk <4° hkrati**. Odstotki vključujejo tudi pravilne, a negotove ocene; ločen confident_success je v CSV. Kontrolna mreža `empty` je neodvisni `mapping`, ne certificirano prazna soba.','',
 '## Kamere in dejanske zakasnitve','', '| Način | Zahtevano Hz | Dejanske skupine Hz | Mediana / P95 do uporabne semantike [s] |','|---|---:|---:|---:|']
 frames=read(D/'query/front_1hz/fixed-observations.json');lat=[f['available_at']-f['timestamp'] for f in frames];duration=float(np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz')['times'][-1]-np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz')['times'][0]);lines.append(f'| front_1hz (ponovna uporaba) | 1 | {len(frames)/duration:.3f} | {np.median(lat):.3f} / {np.percentile(lat,95):.3f} |')
 for mode in MODES[1:]:
  r=read(D/'query'/mode/'runtime.json');lines.append(f'| {mode} | {r["target_hz"]} | {r["actual_group_hz"]:.3f} | {r["median_latency_s"]:.3f} / {r["p95_latency_s"]:.3f} |')
 lines+=['','RTX 5090; modela naložena in ogreta enkrat. V vsakem načinu je en delavec, tri kamere tečejo zaporedno. Termini med zasedenostjo se preskočijo, skupina postane uporabna po koncu vseh treh kamer in projekcije ter po koncu podpornega skena. Uporablja se samo že razpoložljiva semantika, stara največ 1,5 s; položaj opažanja se prenese s kolesno odometrijo. Maske se ne lepijo na nove slike. Časi novih treh kamer vključujejo dekodiranje, Florence, SAM in projekcijo v pomnilniku, izključujejo HTTP/prenos arhiva ter shranjevanje PNG. Sprednja kamera ohrani prej izmerjene čase, vključno s takratnim projekcijskim I/O; njena stara Florence meritev ne vključuje začetnega odpiranja RGB, nove meritve treh kamer pa dekodiranje vključujejo. Čas semantike ni čas izračuna poze. [Shranjene zaznave in dogodki](../query/) · [čas lokalizatorjev](summary.csv).','',
 '![Zemljevidi](maps.png)','![Predmeti](map-objects.png)','![Trajektorije](trajectories.png)','',
 'Vsi izrisi imajo lestvico **0 cm zeleno → 30 cm rdeče**, večje napake so nasičeno rdeče. Odseki s polno črto so vključeni v masko, črtkani so izločeni iz imenovalca. Črna je referenca; siva manjkajoča ocena. Posamični izrisi imajo isti obseg osi znotraj primerjave.','',
 '[Metrike CSV](summary.csv) · [napake po vseh pozah, gzip CSV](poses-errors.csv.gz) · [mreže](maps/) · [prostorski seznam](objects.json) · [posamične trajektorije](trajectories/) · [preverjanje](validation.json).','',
 'Qwen faza ponovno uporablja 15 preverjenih celotnih voženj iz 25.11.26 in ponovno izračuna njihove metrike na novi maski. Vsaka nova konfiguracija se požene enkrat. Gemma ohrani iste zaznave Florence, maske SAM, časovne asociacije in nastavitve; zamenja klasifikacijo ter ponovno zgradi odvisne filtre, mreže in sezname. Surove slike/maskni predpomnilnik/podvojeni vmesni teki ostanejo lokalno.','',
 'Pred objavo je bilo izločenih šest tehnično neveljavnih bonusnih voženj: dodaten pogoj sprejetega popravka je nenamerno spreminjal štetje močnih podpor. Regresija zdaj izrecno pokrije podporo med potrjevanjem. Končne vožnje uporabljajo enako LiDAR-štetje kot adaptive_lidar; pragovi ostanejo isti in slikovna inferenca ni ponovljena. [Popravek in izključeni teki](../technical-correction.json).', '', 'AMCL iz obstoječih rezultatov prejme GT začetno pozo in ni neposredno primerljiv s tem neznanim začetkom; ni vključen v lestvico. Podatki LILocBench, Trekel et al., CC BY-NC-SA 4.0.']
 b=[r for r in summary if r['map']=='three' and r['method']=='adaptive_objects_bonus'];base=next(r for r in summary if r['map']=='three' and r['method']=='baseline');lidar=next(r for r in summary if r['map']=='three' and r['method']=='adaptive_lidar');lines += ['', '## Sklep na trikamerni mreži', '', f'Izhodišče doseže {base["n"]}/{base["N"]}, adaptive_lidar {lidar["n"]}/{lidar["N"]}. Bonus: '+ '; '.join(f'{r["camera_mode"]}: {r["n"]}/{r["N"]} ({r["percent"]:.2f} %)' for r in b)+'. Razlike veljajo za ta zamrznjeni enkratni preizkus; višja zahtevana frekvenca sama ne zagotavlja boljše lokalizacije.']
 if phase=='gemma':
  audit=read(D/'gemma/classification-audit.json');oa=read(D/'gemma/objects-audit.json');lines += ['', '## Gemmina gradnja', '', f'Gemma je dala {audit["valid_frames"]}/{audit["frames"]} veljavnih strukturiranih odgovorov; neveljavni odgovori ostanejo uncertain in ne povzročijo odstranitve. Ponovno je uporabljenih {audit["frames"]-audit["new_pending_at_start"]} podpisanih zapisov. Klasifikacija in njen izvoz sta trajala {audit["wall_s"]/3600:.2f} h; to je offline priprava zemljevida, ne online zakasnitev. Štiri neodvisne zahteve, 8192 tokenov konteksta na zahtevo, isti pozivi, vzorčenje in seme. Končni poenoteni seznam ima {oa["final_canonical_hypotheses"]} prostorskih hipotez, od tega {oa["reliable_fixed"]} zanesljivo lociranih fixed. Začetna agregacija pred poenotenjem je ločeno označena v build-audit.json.', '', '[Klasifikacija](classification-audit.json) · [končni seznam — pregled](objects-audit.json) · [nova geometrija](map-build-audit.json) · [ponovna uporaba geometrijsko enakih voženj](reuse-audit.json) · [zagon izvajalnika](runtime-startup.json).']
 if phase=='qwen':lines += ['', 'Qwenova primerjalna osnova je zamrznjena na prvi objavljeni commit '+read(D/'phase1-publication.json')['commit']+'. Povzetek in celotni CSV poz sta iz te objave, ne iz pozneje spremenljivih lokalnih vmesnih datotek. Pozno končani stari delavec je prepisal en lokalni predpomnilnik; ta je izločen. Objavljeni Qwenovi rezultati in pragovi ostanejo nespremenjeni. [Zamrznjena osnova](frozen-publication.json) · [tehnični zapis](../technical-correction.json).']
 (dest/'README.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':report(sys.argv[1])
