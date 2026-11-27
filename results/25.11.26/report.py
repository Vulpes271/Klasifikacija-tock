"""Post-hoc metrics, drift and uniform 0-30 cm trajectory visualizations."""
from pathlib import Path
import sys,csv,time,json,gzip,shutil
import numpy as np
D=Path(__file__).resolve().parent;ROOT=D.parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(D))
from common import *
from maintenance.run_reverse_short import wrap

def table(p):return list(csv.DictReader(Path(p).open()))
def value(r,k):return float(r[k]) if r.get(k) not in [None,''] else np.nan
def arrays(rows):return np.array([[value(r,k) for k in ['x','y','yaw_rad']] for r in rows])
def summary_error(est,gt,selected):
    present=np.isfinite(est).all(axis=1);pos=np.linalg.norm(est[:,:2]-gt[:,:2],axis=1)*100;yaw=np.abs(np.rad2deg(wrap(est[:,2]-gt[:,2])));good=present&selected;success=good&(pos<10)&(yaw<4);vals=pos[good];angs=yaw[good]
    return dict(n=int(success.sum()),N=int(selected.sum()),missing=int((selected&~present).sum()),rmse_position_cm=float(np.sqrt(np.mean(vals**2))) if len(vals) else None,p95_position_cm=float(np.percentile(vals,95)) if len(vals) else None,rmse_yaw_deg=float(np.sqrt(np.mean(angs**2))) if len(angs) else None,p95_yaw_deg=float(np.percentile(angs,95)) if len(angs) else None),pos,yaw,success

def relative(a,b):
    c=np.cos(a[2]);s=np.sin(a[2]);dx,dy=b[:2]-a[:2];return np.array([c*dx+s*dy,-s*dx+c*dy,wrap(b[2]-a[2])])
def segments(mask):
    e=np.diff(np.r_[False,mask,False].astype(int));return zip(np.flatnonzero(e==1),np.flatnonzero(e==-1))
def drift(est,gt,odom,valid,outside,name,method):
    result=[]
    for episode,(start,end) in enumerate(segments(valid&outside)):
        anchor=start-1 if start>0 and valid[start-1] else start;last=end-1;reference=relative(gt[anchor],gt[last]);wheel=relative(odom[anchor],odom[last]);have=np.isfinite(est[[anchor,last]]).all();local=relative(est[anchor],est[last]) if have else np.full(3,np.nan);distance=float(np.linalg.norm(np.diff(gt[anchor:end,:2],axis=0),axis=1).sum())
        result.append(dict(map=name,method=method,episode=episode,start_scan=start,end_scan=last,anchor_scan=anchor,scans=end-start,distance_m=distance,wheel_drift_m=float(np.linalg.norm(wheel[:2]-reference[:2])),wheel_yaw_drift_deg=float(abs(np.degrees(wrap(wheel[2]-reference[2])))),relative_estimate_drift_m=float(np.linalg.norm(local[:2]-reference[:2])) if have else None,relative_estimate_yaw_drift_deg=float(abs(np.degrees(wrap(local[2]-reference[2])))) if have else None,missing_endpoint=not have))
    return result

def stable_time(rows,gt,valid,confident=False):
    start=None
    for r in rows:
        i=int(r['scan_index']);est=np.array([value(r,k) for k in ['x','y','yaw_rad']]);good=bool(valid[i] and np.isfinite(est).all() and np.linalg.norm(est[:2]-gt[i,:2])<.1 and abs(np.degrees(wrap(est[2]-gt[i,2])))<4 and (not confident or r['uncertain']=='False'))
        if good:
            if start is None:start=float(r['elapsed_s'])
            if float(r['elapsed_s'])-start>=1.:return start,float(r['elapsed_s'])
        else:start=None
    return None,None

def metrics():
    cfg=read(D/'protocol.json');a=dict(np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz'));gt=a['gt'];valid=a['has_gt']&np.isfinite(gt).all(axis=1);selection=table(ROOT/'docs/lilocbench-relocalization/scan-coverage.csv');covered=np.array([r['covered']=='True' for r in selection]);room=np.array([r['room']=='True' for r in selection]);assert (valid&covered).sum()==7550 and (valid&covered&room).sum()==478
    driving=[];drifts=[];combined=[];traces={};global_episodes=[];global_stats=[];runtimes=[]
    for name in MAPS:
        for method in METHODS:
            folder=D/'runs/driving'/f'{name}-{method}';rows=table(folder/'poses.csv');assert len(rows)==len(gt)==8982;est=arrays(rows);traces[(name,method)]=(est,rows)
            for i,r in enumerate(rows):assert int(r['scan_index'])==i and float(r['timestamp'])==a['times'][i]
            unknown=np.array([r['uncertain']=='True' for r in rows]);d=drift(est,gt,a['odom'],valid,~covered,name,method);drifts+=d;ends=[r['relative_estimate_drift_m'] for r in d if r['relative_estimate_drift_m'] is not None]
            for region,select in [('covered',valid&covered),('room',valid&covered&room),('outside',valid&~covered)]:
                stat,pos,yaw,success=summary_error(est,gt,select);driving.append(dict(map=name,method=method,region=region,**stat,confident_success=int((success&~unknown).sum()),confident_wrong=int((select&np.isfinite(est).all(axis=1)&~unknown&~success).sum()),uncertain_success=int((success&unknown).sum()),uncertain=int((unknown&select).sum()),mean_lidar_weight=float(np.mean([value(r,'lidar_weight') for r in rows])),semantic_supported_scans=sum(r['semantic_strong']=='True' for r in rows) if method=='adaptive_objects' else 0,maximum_strong_streak=max(int(r.get('strong_streak') or 0) for r in rows),restored_lidar_scans=sum(float(r['lidar_weight'])>=.8 and int(r.get('strong_streak') or 0)>=5 for r in rows),known_area_scans=sum(r['known_area']=='True' for r in rows),outside_drift_endpoint_median_m=float(np.median(ends)) if ends else None,outside_drift_endpoint_p95_m=float(np.percentile(ends,95)) if ends else None,outside_drift_missing_endpoints=sum(r['missing_endpoint'] for r in d)))
            for i,r in enumerate(rows):combined.append(dict(map=name,method=method,scan_index=i,timestamp=float(r['timestamp']),x=est[i,0] if np.isfinite(est[i,0]) else None,y=est[i,1] if np.isfinite(est[i,1]) else None,yaw_rad=est[i,2] if np.isfinite(est[i,2]) else None,has_gt=bool(valid[i]),covered=bool(covered[i]),room=bool(room[i]),position_error_cm=float(pos[i]) if np.isfinite(pos[i]) else None,yaw_error_deg=float(yaw[i]) if np.isfinite(yaw[i]) else None,success=bool(valid[i] and np.isfinite(pos[i]) and pos[i]<10 and yaw[i]<4),uncertain=r['uncertain']=='True',lidar_weight=value(r,'lidar_weight'),semantic_matches=int(r['semantic_matches'])))
            meta=read(folder/'complete.json');runtimes.append(dict(map=name,method=method,kind='driving',reused=bool(meta.get('reused')),wall_s=meta.get('wall_s'),processing_sum_s=sum(value(r,'processing_s') for r in rows)))
            gf=D/'runs/global'/f'{name}-{method}';rs=table(gf/'poses.csv');times=[];confidence=[];processing_times=[]
            for episode in range(10):
                used=[r for r in rs if int(r['episode'])==episode];assert used;first=int(used[0]['start_scan']);assert first==cfg['global_start_indices'][episode];start,confirmed=stable_time(used,gt,valid);cs,cc=stable_time(used,gt,valid,True);processing_to_stable=sum(value(r,'processing_s') for r in used if confirmed is not None and float(r['elapsed_s'])<=confirmed) if confirmed is not None else None
                global_episodes.append(dict(map=name,method=method,episode=episode,start_scan=first,start_timestamp=float(a['times'][first]),start_covered=bool(covered[first]),success=confirmed is not None,stable_start_s=start,time_to_stable_confirmation_s=confirmed,processing_sum_to_stable_s=processing_to_stable,confident_success=cc is not None,confident_time_s=cc,observed_horizon_s=float(used[-1]['elapsed_s']),gt_missing=sum(not valid[int(r['scan_index'])] for r in used)))
                if confirmed is not None:times.append(confirmed);processing_times.append(processing_to_stable)
                if cc is not None:confidence.append(cc)
            global_stats.append(dict(map=name,method=method,n=len(times),N=10,success_percent=10*len(times),time_median_s=float(np.median(times)) if times else None,time_p95_s=float(np.percentile(times,95)) if times else None,censored=10-len(times),confident_n=len(confidence),processing_to_stable_median_s=float(np.median(processing_times)) if processing_times else None,processing_to_stable_p95_s=float(np.percentile(processing_times,95)) if processing_times else None))
            gm=read(gf/'complete.json');runtimes.append(dict(map=name,method=method,kind='global',reused=False,wall_s=gm['wall_s'],processing_sum_s=sum(value(r,'processing_s') for r in rs)))
    csvwrite(D/'driving-summary.csv',driving);csvwrite(D/'outside-drift.csv',drifts);csvwrite(D/'poses-errors.csv',combined);
    with (D/'poses-errors.csv').open('rb') as source, gzip.GzipFile(filename=str(D/'poses-errors.csv.gz'),mode='wb',mtime=0) as target:shutil.copyfileobj(source,target)
    csvwrite(D/'global-episodes.csv',global_episodes);csvwrite(D/'global-summary.csv',global_stats);csvwrite(D/'runtime.csv',runtimes)
    wheel=[r for r in drifts if r['map']=='original' and r['method']=='baseline'];csvwrite(D/'wheel-only-outside-drift.csv',[{k:v for k,v in r.items() if k not in ['map','method','relative_estimate_drift_m','relative_estimate_yaw_drift_deg','missing_endpoint']} for r in wheel]);plots(traces,gt,valid,covered,global_stats);write_readme(driving,global_stats,wheel);return driving,global_stats

def plots(traces,gt,valid,covered,global_stats):
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap,Normalize
    from matplotlib.collections import LineCollection
    from matplotlib.lines import Line2D
    cmap=LinearSegmentedColormap.from_list('position_error',['#009b35','#ffda20','#d90000']);norm=Normalize(0,30,clip=True);bounds=read(D/'protocol.json')['matcher']['allowed_xyxy'];map_bounds=list(bounds);all_xy=np.concatenate([gt[valid,:2],*[v[0][np.isfinite(v[0]).all(axis=1),:2] for v in traces.values()]]);bounds=[min(bounds[0],float(all_xy[:,0].min())-1),min(bounds[1],float(all_xy[:,1].min())-1),max(bounds[2],float(all_xy[:,0].max())+1),max(bounds[3],float(all_xy[:,1].max())+1)];dest=D/'trajectories';dest.mkdir(exist_ok=True)
    fig,axes=plt.subplots(3,5,figsize=(23,15),sharex=True,sharey=True)
    for col,name in enumerate(MAPS):
        grid=np.load(D/'maps'/name/'occupancy.npy')
        image=np.where(grid==100,0,np.where(grid==0,1,.7))
        for row,method in enumerate(METHODS):
            est,rs=traces[(name,method)];pos=np.linalg.norm(est[:,:2]-gt[:,:2],axis=1)*100
            def draw(ax):
                ax.imshow(image,origin='lower',extent=[-25,25,-25,25],cmap='gray',vmin=0,vmax=1);ax.plot(gt[:,0],gt[:,1],color='black',lw=.4,alpha=.35)
                finite=np.isfinite(est).all(axis=1);pair=finite[:-1]&finite[1:]&valid[:-1]&valid[1:];segments=np.stack([est[:-1,:2],est[1:,:2]],axis=1);errors=np.maximum(pos[:-1],pos[1:]);known=covered[:-1]&covered[1:]
                for select,style in [(pair&known,'solid'),(pair&~known,'dashed')]:ax.add_collection(LineCollection(segments[select],cmap=cmap,norm=norm,array=errors[select],linewidths=1.1,linestyles=style))
                missing=valid&~finite;ax.scatter(gt[missing,0],gt[missing,1],s=3,c='gray');ax.set(xlim=(bounds[0],bounds[2]),ylim=(bounds[1],bounds[3]),aspect='equal',title=f'{name} / {method}')
            draw(axes[row,col]);single,ax=plt.subplots(figsize=(9,8));draw(ax);single.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),ax=ax,label='position error [cm]; >=30 saturated red');single.tight_layout();single.savefig(dest/f'{name}-{method}.png',dpi=140);plt.close(single)
    fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),ax=axes.ravel().tolist(),label='position error [cm]; same 0 green -> 30 red for every method',fraction=.015,pad=.01);fig.savefig(D/'trajectories-comparison.png',dpi=140,bbox_inches='tight');plt.close(fig)
    fig,axes=plt.subplots(1,5,figsize=(21,4),sharey=True)
    for ax,name in zip(axes,MAPS):
        for method in METHODS:
            rs=[r for r in table(D/'global-episodes.csv') if r['map']==name and r['method']==method and r['success']=='True'];t=sorted(float(r['time_to_stable_confirmation_s']) for r in rs);ax.step([0]+t+[30],[0]+list(np.arange(1,len(t)+1)/10)+[len(t)/10],where='post',label=method)
        ax.set(title=name,xlim=(0,30),ylim=(0,1),xlabel='recording time to stable pose [s]');ax.grid(alpha=.3)
    axes[0].set_ylabel('successful starts / all 10');axes[-1].legend(fontsize=7);fig.tight_layout();fig.savefig(D/'global-success-time.png',dpi=160);plt.close(fig)
    # Native maps and spatial objects; labels are hypotheses, not GT identities.
    objects=read(D/'objects.json')['objects'];fig,axes=plt.subplots(1,5,figsize=(23,5))
    for ax,name in zip(axes,MAPS):
        grid=np.load(D/'maps'/name/'occupancy.npy');ax.imshow(np.where(grid==100,0,np.where(grid==0,1,.7)),origin='lower',extent=[-25,25,-25,25],cmap='gray',vmin=0,vmax=1)
        for label,color in [('fixed','royalblue'),('movable','orangered'),('uncertain','purple')]:
            os=[o for o in objects if o['permanence']==label and o['position_reliable']];ax.scatter([o['position']['x'] for o in os],[o['position']['y'] for o in os],s=4,c=color,alpha=.6,label=label)
        ax.set(xlim=(map_bounds[0],map_bounds[2]),ylim=(map_bounds[1],map_bounds[3]),aspect='equal',title=name)
    axes[-1].legend(fontsize=7);fig.tight_layout();fig.savefig(D/'maps-objects.png',dpi=160);plt.close(fig)

def write_readme(driving,glob,wheel):
    def fmt(v,n=2):return '—' if v is None else f'{v:.{n}f}'
    covered=[r for r in driving if r['region']=='covered'];room=[r for r in driving if r['region']=='room'];lines=[]
    for r in covered:
        rr=next(x for x in room if x['map']==r['map'] and x['method']==r['method']);lines.append(f"| {r['map']} | {r['method']} | {r['n']}/{r['N']} | {rr['n']}/{rr['N']} | {fmt(r['rmse_position_cm'])} / {fmt(r['p95_position_cm'])} | {fmt(r['rmse_yaw_deg'])} / {fmt(r['p95_yaw_deg'])} | {r['missing']} | {fmt(r['outside_drift_endpoint_median_m'],3)} / {fmt(r['outside_drift_endpoint_p95_m'],3)} |")
    glines=[f"| {r['map']} | {r['method']} | {r['n']}/{r['N']} | {fmt(r['time_median_s'])} / {fmt(r['time_p95_s'])} | {r['censored']} | {r['confident_n']} |" for r in glob];audit=read(D/'map-build-audit.json');e=read(D/'evidence-audit.json');wm=[r['wheel_drift_m'] for r in wheel]
    text=f'''# Prostorski seznam predmetov in prilagodljivo uteževanje — 25. 11. 2026

Končana primerjava **petih mrež × treh lokalizatorjev**. Testni vhod je v vseh primerih originalni `static_0`, ista kolesna odometrija in uradna kalibracija. Uspeh pomeni **položaj <10 cm IN zasuk <4°**. GT ni vhod nobenega novega lokalizatorja, razvrščanja zanesljivosti ali opazovanja predmetov; uporablja se samo v naknadni evalvaciji. Pri gradnji zemljevida so dovoljene mapirne poze `lt_changes_0`. [Zamrznjeni protokol](protocol.json).

## Zemljevid in objects.json

Tri-kamerni zemljevid je **dejansko ponovno zgrajen iz vseh 6540 skenov lt_changes_0** z obstoječim filtrom/integratorjem; celico za celico je enak prejšnji mreži. Ostale obstoječe mreže so ponovno uporabljene. `original`: brez filtra; `front`: ena kamera; `three`: tri kamere; `tracked`: zadnji zemljevid s sledenjem iz 21. 11.; `empty`: neodvisni kontrolni mapping (ni zagotovljeno prazen prostor).

Ob vsaki native LiDAR mreži je isti [objects.json](objects.json), tudi prek `maps/<ime>/objects.json`. Iz {audit['observations']} opažanj vseh treh mapirnih kamer iz pilota 04 nastane {audit['object_hypotheses']} hipotez, {audit['reliable_fixed']} zanesljivo umeščenih fixed hipotez in {audit['conflicts']} konfliktov. Razred, ID, lega/površinsko območje, fixed/movable/uncertain, zanesljivost in število opažanj so izrecni. Kanonična vrsta in bližina ≤0,6 m od fiksnega sidra združita ponovitve; konflikt ostane uncertain, brez podpore je lega null. Imena fixed razredov so dodatno poenotena (npr. white door/doors → door). Za zanesljivo lego so potrebni ≥3 časi čez ≥0,5 s in omejen raztros. ID ni ročno potrjena fizična identiteta; veliki predmeti se lahko razcepijo na površinske hipoteze. Isti seznam pri vseh mrežah izolira učinek geometrije; kontrola ne dobi seznama iz query GT ali nove semantične prednosti.

![Primarna ponovno zgrajena mreža s predmeti in ID-ji](primary-map-objects.png)

![Vse mreže in predmeti](maps-objects.png)

## Metode in realna omejitev opazovanj

- **baseline:** nespremenjeni sekvenčni matcher s potrjevanjem oddaljenih predlogov in odometrijo; pet shranjenih celotnih voženj je ponovno uporabljenih po preverbi kode, parametrov, skenov in mreže.
- **adaptive_lidar:** ista geometrijska mreža in isti lokalni/globalni matcher, dodatno SE(2) uteževanje korekcije proti odometrijski napovedi. Šibek/dvoumen fit: LiDAR 0,1, odometrija 0,9; zavrnjen LiDAR: samo odometrija. Pet zaporednih močnih podpor (≥0,20 s) obnovi utež LiDAR 0,8. Močna podpora zahteva score ≥0,35, margin ≥0,03, ≥50 % ujemanj in ≥70 % znanih zadetkov. Poza je do potrditve negotova. To je eksplicitno linearno mešanje translacije z ovitim kotnim residualom (predikcija + utež × korekcija), ne učenje kovarianc ali popoln probabilistični filter. Prvi potrjeni globalni predlog vzpostavi koordinatni okvir brez začetne poze; do nove potrditve je lahko negotov.
- **adaptive_objects:** enako uteževanje, močna podpora pa potrebuje še **več prostorsko skladnih fixed predmetov** iz naloženega seznama. ≥2 različna ID-ja, razdalja opaženih predmetov ≥0,75 m, residual ≤0,50 m in mediana ≤0,35 m, prednost prve asociacije pred drugo ≥0,10 m. En predmet, podvojena maska, nasprotujoč razred, odsotna/zastarela opazovanja ne potrdijo znanega območja. Pet zaporednih skupnih podpor znova okrepi LiDAR. Algoritemska oznaka znanega območja ni referenčna maska pokritosti.

Za query so **ponovno uporabljeni celotni shranjeni native Florence OD odgovori** na približno 1 Hz sprednjih slikah. Nova SAM segmentacija je izračunana le za door/window/radiator/cabinet. Ni novih Florence ali Qwen inferenc. Izvirne maske in ≥3 kalibrirani sklenjeni LiDAR zadetki dajo lokalno površinsko lego; najbližja skupina in preverjanje razpona zmanjšata ozadje, ne zagotavljata semantične pravilnosti. {e['frames']} slik daje {e['observations']} opazovanj, {e['frames_with_objects']} slik ima opažanja in {e['frames_with_multiple_objects']} več opažanj. LiDAR rangov ne filtriramo in ne prenašamo maske na novo sliko. Predmeti so med časi pomaknjeni z relativno odometrijo. Razpoložljivost vključuje shranjeni čas Florence, novi SAM/obdelavo, projekcijo in konec izvornega skena; opazovanja pred začetkom globalne epizode ali starejša od 1,5 s so izključena. [Evidenca](fixed-observations.json), [revizija](evidence-audit.json).

## Lokalizacija med vožnjo

Vse metode neprekinjeno predvajajo 8982 skenov, brez resetov ob vstopu v sobo ali masko. Glavna maska je točno obstoječi presek: **7550 pokritih GT poz**, od teh **478 v sobi**; **1426 GT poz zunaj** je poročanih ločeno, 6 skenov nima GT. Maska ne vodi uteževanja. Manjkajoča ocena je neuspeh; RMSE/P95 sta nad razpoložljivimi ocenami.

| Mreža | Metoda | Uspeh pokrito | Uspeh soba | Položaj RMSE / P95 [cm] | Zasuk RMSE / P95 [°] | Manjkajoče pokrito | Dodatni drift zunaj, med/P95 [m] |
|---|---|---:|---:|---:|---:|---:|---:|
'''+ '\n'.join(lines)+f'''

[Celotna tabela](driving-summary.csv) vključuje tudi confident_success, negotove ocene, sekundarne sobne/zunanje RMSE/P95 in uteži. Geometrijski uspeh ne zahteva confident zastavice, skladno z dosedanjim protokolom; zato oba podatka nista zamenljiva. CSV dodatno loči `confident_wrong` (zanesljivo označena, a geometrijsko napačna ocena) in `uncertain_success` (pravilna, a negotova ocena), da zanesljivosti ne enačimo s pravilnostjo.

### Zunaj skupne pokritosti

Zgornji drift je razlika **relativnega premika ocenjene poti in relativnega GT premika od vstopnega sidra do konca iste neprekinjene zunanje epizode**, brez prištevanja začetne globalne napake. Ni reset algoritma in ne uporablja GT kot vhod odometrije. Posebej je podan čisti wheel-only drift na istih epizodah: mediana/P95 endpointa **{np.median(wm):.3f}/{np.percentile(wm,95):.3f} m**. Slednji je skupen vsem metodam. [Drift po epizodah](outside-drift.csv) · [čisti wheel-only drift](wheel-only-outside-drift.csv). Absolutna lokalizacijska napaka zunaj je ločena v driving-summary; ni poimenovana čisti odometrijski drift.

## Globalna lokalizacija brez začetne poze

[Istih 10 naključnih začetkov](global-starts.json), seme 42, vzorčeno brez ponavljanja iz časovnih indeksov, ne iz GT ali pokritosti. Vsak nov zagon ima `pose=None`, isti široki iskalni prior in samo relativno kolesno odometrijo; začetne poze lokalizator ne prejme. Za vse 15 konfiguracij so ista **30 s** okna. Nekatera se časovno prekrivajo, zato niso neodvisni statistični vzorci. Stabilna pravilna poza pomeni **≥1 s neprekinjenega geometrijskega uspeha** z veljavnim GT. Primarni čas je čas posnetka od začetnega skena do konca potrditve te stabilnosti; začetek stabilnega intervala je v CSV. To ni stenski čas CPU. CSV posebej vsebuje vsoto izmerjenih obdelav do stabilnosti in njeno mediano/P95, časi celotnih konfiguracij pa so v runtime.csv. Neuspešni zagoni so desno cenzurirani ob 30 s, ne pretvorjeni v uspeh ali vstavljeni v percentile. Mediana/P95 velja samo za uspešne zagone. Globalna evalvacija uporablja vse veljavne GT poze okna, ne le pokritih; pokritost začetka je zapisana naknadno. Confident stabilnost je ločena sekundarna kolona.

| Mreža | Metoda | Uspešni zagoni | Čas mediana / P95 [s] | Cenzurirani | Confident uspešni |
|---|---|---:|---:|---:|---:|
'''+ '\n'.join(glines)+'''

[Posamične epizode](global-episodes.csv) · [povzetek](global-summary.csv).

![Delež vseh začetkov s stabilno pravilno pozo do časa t](global-success-time.png)

## Trajektorije z isto lestvico

**0 cm zeleno → 30 cm rdeče**, linearno, večje napake saturirajo rdeče. Lestvica je enaka v vseh 15 izrisih in ne uporablja zasuka ali normalizacije po posamezni metodi. Siva pomeni manjkajočo oceno; solid segment je znotraj skupne pokritosti, črtkan zunaj. Tanka črna je referenca. Ocenjene poti so barvane; skupne osi zajamejo vse ocenjene in referenčne položaje, zato veliki odkloni niso odrezani. GT se ne uporablja za odločanje.

![Vse trajektorije](trajectories-comparison.png)

[Native mreže in seznami](maps/) · [Posamični izrisi](trajectories/) · [napake po pozah — stisnjen CSV](poses-errors.csv.gz).

## AMCL, časi in ponovljivost

Shranjeni AMCL zagoni so popisani v [amcl-compatibility.csv](amcl-compatibility.csv). Izvorni AMCL replay prejme začetno pozo iz reference; zato noben od teh zagonov ni neposredno primerljiv z novim protokolom brez podane začetne poze in GT samo za evalvacijo. Niso vključeni v lestvico uspešnosti ali v globalne čase in niso ponovno zagnani. To izrecno loči neprimerljive meritve od manjkajoče metode.

Pri prvem tehničnem poskusu je bil argument obstoječe funkcije `deltas(odom, enabled)` napačno nastavljen na False. Ti zagoni so imeli ničelno odometrijo, so izrecno neveljavni, ostanejo v lokalnem predpomnilniku in niso vključeni v nobeno tabelo ali izris te primerjave. Popravek uporablja True ter pred vsakim zagonom zahteva točen hash odometrije izhodišč; dodan je regresijski test. Mreže, maske in pragovi se niso spremenili. [Tehnični popravek in poraba](technical-correction.json).

Vsaka nova konfiguracija ima en veljaven celoten prehod, globalna pa po en veljaven prehod za vsakega od istih desetih začetkov. Baseline driving je preverjeno ponovno uporabljen. Pred polnimi prehodi so izvedeni tehnični preizkusi 120 skenov za tri metode ter funkcijski testi šibkega/močnega prehoda in časovne/mnogopredmetne asociacije. Pragovi niso prilagojeni rezultatom. Štirje CPU procesi, po ena BLAS nit; časi niso mikrobenchmark in vključujejo souporabo CPU. [Časi](runtime.csv). Velike maskne/projekcijske priprave, podvojeni vmesni zapisi voženj in raw podatki ostanejo lokalno, izrisi/tabele/koda pa so objavljeni. Celotni CSV napak po pozah je zaradi velikosti objavljen kot standardni gzip CSV; lokalna nestisnjena kopija ostane ohranjena.

Koda: [common.py](common.py), [prepare.py](prepare.py), [adaptive.py](adaptive.py), [run.py](run.py), [fixed_masks.py](fixed_masks.py), [evidence.py](evidence.py), [report.py](report.py), [test_adaptive.py](test_adaptive.py). [Preverjanje](validation.json).

LILocBench: Trekel et al., IROS 2025, CC BY-NC-SA 4.0.
'''
    # Concrete per-grid outcome; no post-hoc parameter selection.
    text+='\n## Opazljivost stalnih predmetov in rezultat dodatnega seznama\n\n'
    text+='| Mreža | Skeni z močno podporo predmetov | Najdaljše skupno močno zaporedje | Skeni z obnovljeno visoko utežjo LiDAR |\n|---|---:|---:|---:|\n'
    for row in covered:
        if row['method']=='adaptive_objects':text+=f"| {row['map']} | {row['semantic_supported_scans']} | {row['maximum_strong_streak']} | {row['restored_lidar_scans']} |\n"
    text+='\nVisoka utež zahteva pet zaporednih skupnih podpor. Če naravna opažanja tega ne dosežejo, je pravilnost prehoda potrjena samo s funkcijskim testom; vožnja ostane pretežno odometrijska in negotova. To omeji sklep o uporabnosti samega seznama: primerjamo konkreten zamrznjeni detektor, vidnost in pragove, ne idealne semantične lokalizacije. Pragovi po tem vpogledu niso bili spremenjeni.\n\n'
    for name in MAPS:
        aa=next(r for r in covered if r['map']==name and r['method']=='adaptive_lidar');bb=next(r for r in covered if r['map']==name and r['method']=='adaptive_objects');text+=f"- **{name}**: dodatek seznama spremeni geometrijski uspeh {aa['n']}/{aa['N']} → {bb['n']}/{bb['N']} ({100*(bb['n']-aa['n'])/aa['N']:+.2f} odstotne točke). To je en preizkus; frekvenca in omejena vidnost stalnih predmetov sta bistveni za razlago.\n"
    (D/'README.md').write_text(text)
if __name__=='__main__':metrics()
