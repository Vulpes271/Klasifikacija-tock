"""Causal mask-availability audit and post-hoc evaluation on the frozen room mask."""
from pathlib import Path
import csv,json,sys,platform,time
import numpy as np
from PIL import Image
import yaml
D=Path(__file__).resolve().parent;ROOT=D.parents[2];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(D))
from object_map import read,write,csvwrite
from llm_object_classifier.box_segmentation import digest
from llm_object_classifier.localization_pilot import project_scan,transform_tree,pose_table
import maintenance.run_sequential_scan_to_map as tracking

def rows(path):return tracking.load_rows(path,dict(variants=['tracked'],modes=['wheel_odometry']))
def finish():
    cfg=read(D/'protocol.json');assert (D/'image-smoke.json').exists() and read(D/'image-smoke.json')['passed'];assert read(D/'replay-audit.json')['passed'];assert not read(D/'depth-audit.json')['local_registered_rgbd_available']
    a=rows(D/'A');b=rows(D/'B/full');assert len(a)==len(b)==8982
    # Confirms that the causal raw-A estimates used to select image jobs are
    # exactly the states of B, including confidence. This shortcut is conditional
    # on the strict no-depth gate; never valid after an authorized ray removal.
    for x,y in zip(a,b):
        assert x['timestamp']==y['timestamp'] and x['has_estimate']==y['has_estimate']
        assert x['uncertain']==y['uncertain'] and x['pending']==y['pending']
        if x['has_estimate']:assert np.allclose([x[k] for k in ['x','y','yaw_rad']],[y[k] for k in ['x','y','yaw_rad']],rtol=0,atol=1e-12)
    detections=[read(p) for p in sorted((D/'detections').glob('*.json'))];completed=sorted([r for r in detections if 'available_at' in r],key=lambda r:r['available_at']);current=None;j=0;scan_rows=[]
    for i,row in enumerate(b):
        t=row['timestamp']
        while j<len(completed) and completed[j]['available_at']<=t:current=completed[j];j+=1
        previous=b[i-1] if i else None;pose_ok=bool(previous and previous['has_estimate'] and previous['uncertain']=='False' and previous['pending']=='False' and previous['match_accepted']);fresh=bool(current and 0<=t-current['timestamp']<=.6);mask_ok=bool(fresh and current['status']=='ok' and any(r['mask_reliable'] for r in current['regions']));reason='pose_unreliable' if not pose_ok else 'no_available_mask' if current is None else 'mask_stale' if not fresh else 'mask_uncertain' if not mask_ok else 'missing_registered_rgbd'
        assert current is None or current['available_at']<=t
        scan_rows.append(dict(scan_index=i,timestamp=t,pose_reliable=pose_ok,mask_job=current['job'] if current else None,source_image_timestamp=current['timestamp'] if current else None,mask_available_at=current['available_at'] if current else None,mask_fresh=fresh,mask_reliable=mask_ok,depth_authorized=False,removed_hits=0,filter_used=False,raw_fallback=True,reason=reason))
    csvwrite(D/'scan-filtering.csv',scan_rows)
    selection=list(csv.DictReader((ROOT/'docs/lilocbench-relocalization/scan-coverage.csv').open()));stats=[];combined=[]
    for name,rs in [('A',a),('B',b)]:
        for r,s in zip(rs,selection):
            assert r['scan_index']==int(s['scan_index']) and r['timestamp']==float(s['timestamp']);r['variant']=name;r['covered']=s['covered']=='True';r['evaluation_room']=s['room']=='True';r['included_room']=bool(r['covered'] and r['evaluation_room'] and r['has_gt'])
        selected=[r for r in rs if r['included_room']];assert len(selected)==478;est=[r for r in selected if r['has_estimate']];stats.append(dict(variant=name,n=sum(r['success'] for r in selected),N=478,missing=478-len(est),rmse_position_cm=float(np.sqrt(np.mean([r['position_error_cm']**2 for r in est]))),p95_position_cm=float(np.percentile([r['position_error_cm'] for r in est],95)),rmse_yaw_deg=float(np.sqrt(np.mean([r['yaw_error_deg']**2 for r in est]))),p95_yaw_deg=float(np.percentile([r['yaw_error_deg'] for r in est],95)),processing_sum_s=sum(r['processing_s'] for r in rs)))
        csvwrite(D/f'{name}-poses.csv',rs);csvwrite(D/f'{name}-room-poses.csv',selected);combined+=rs
    csvwrite(D/'localization.csv',stats);write(D/'localization.json',stats)
    valid=[r for r in completed if r['status']=='ok'];latencies=[r['image_to_mask_s'] for r in valid];duration=b[-1]['timestamp']-b[0]['timestamp'];gaps=np.diff([r['available_at'] for r in valid]);quality=sum(any(m['mask_reliable'] for m in r['regions']) for r in valid)
    summary=dict(scans=8982,room_reference_poses=478,nominal_image_request_hz=1.,actual_inference_images=len(completed),successful_images=len(valid),images_with_reliable_2d_mask=quality,effective_image_hz=len(completed)/duration,median_refresh_gap_s=float(np.median(gaps)) if len(gaps) else None,p95_refresh_gap_s=float(np.percentile(gaps,95)) if len(gaps) else None,image_to_2d_mask_median_s=float(np.median(latencies)) if latencies else None,image_to_2d_mask_p95_s=float(np.percentile(latencies,95)) if latencies else None,image_to_filter_usable_mask_s=None,reason_no_usable_mask='missing registered RGB-D; no candidates authorized',removed_lidar_hits=0,filter_used_scans=0,filter_used_fraction=0.,room_filter_used_scans=0,pose_and_fresh_reliable_2d_mask_scans=sum(r['pose_reliable'] and r['mask_reliable'] for r in scan_rows),baseline_reused=True,B_replayed_full=True,trajectories_identical=True,future_masks_used=0,new_qwen_calls=0)
    write(D/'summary.json',summary);plots(a,b,cfg);examples(valid,b);validation=dict(passed=True,same_map_scan_motion=True,full_pose_and_confidence_identity=True,selection_uses_only_causal_estimated_pose_and_odometry=True,query_gt_only_in_evaluation=True,same_478_reference_poses=True,no_removed_points_without_rgbd=True,no_old_mask_transferred_to_new_rgb=True,objects_map_sha256=digest(D/'objects.json'),occupancy_sha256=digest(D/'maps/tracked/occupancy.npy'))
    for job in read(D/'image-plan.json'):
        if job['source_pose_timestamp'] is not None:assert job['source_pose_timestamp']<job['timestamp']
        if job['classes']:
            r=b[job['source_pose_scan_index']];assert r['has_estimate'] and r['uncertain']=='False' and r['pending']=='False'
    for r in valid:
        for m in r['regions']:assert digest(D/m['mask_path'])==m['mask_sha256']
    write(D/'validation.json',validation);report(stats,summary);write(D/'source-manifest.json',{p.name:digest(p) for p in D.glob('*.py')});print(json.dumps(dict(stats=stats,summary=summary),indent=2))

def plots(a,b,cfg):
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    grid=np.load(D/'maps/tracked/occupancy.npy');fig,axes=plt.subplots(1,2,figsize=(15,7))
    for ax,bounds in zip(axes,[[-13,-14,18,15],cfg['roi']]):
        ax.imshow(np.where(grid==100,0,np.where(grid==0,1,.7)),origin='lower',extent=[-25,25,-25,25],cmap='gray',vmin=0,vmax=1);ax.plot([r['gt_x'] for r in a],[r['gt_y'] for r in a],color='green',lw=.8,label='reference (evaluation)');ax.plot([r['x'] for r in a],[r['y'] for r in a],color='royalblue',lw=1.2,label='A raw');ax.plot([r['x'] for r in b],[r['y'] for r in b],color='darkorange',ls='--',lw=.8,label='B conservative fallback');ax.set(xlim=(bounds[0],bounds[2]),ylim=(bounds[1],bounds[3]),aspect='equal');ax.legend()
    fig.tight_layout();fig.savefig(D/'trajectories-ab.png',dpi=160);plt.close(fig)
    selected=[r for r in a if r['included_room']];fig,axes=plt.subplots(2,1,figsize=(10,6),sharex=True)
    for ax,key,threshold,label in zip(axes,['position_error_cm','yaw_error_deg'],[10,4],['position error [cm]','yaw error [deg]']):
        ax.plot([r['timestamp']-a[0]['timestamp'] for r in selected],[r[key] for r in selected],label='A = B');ax.axhline(threshold,c='red',ls='--');ax.set_ylabel(label);ax.legend()
    axes[-1].set_xlabel('recording time [s]');fig.tight_layout();fig.savefig(D/'errors-room.png',dpi=160);plt.close(fig)

def examples(valid,b):
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    cfg=read(D/'protocol.json');raw=np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz');times=raw['times'];laser=read(ROOT/'data/lilocbench-filtered-map/static_0/raw.json')['laser'];folder=ROOT/'data/lilocbench-pilot/static_0';tree=transform_tree(yaml.safe_load((folder/'transformations.yaml').read_text()));intr=yaml.safe_load((folder/'camera_front/color/intrinsics.yaml').read_text());ot,op,_=pose_table(folder/'dingo_velocity_controller/odom.txt')
    # Post-hoc illustration selection may use the evaluation room mask; it never
    # changes detections, type selection, input ranges or estimated trajectory.
    room_jobs=[]
    for r in valid:
        i=int(np.searchsorted(times,r['available_at']))
        if i<len(b) and b[i]['included_room'] and any(m['mask_reliable'] for m in r['regions']):room_jobs.append(r)
    pool=room_jobs if len(room_jobs)>=3 else [r for r in valid if any(m['mask_reliable'] for m in r['regions'])];assert pool,'No reliable example masks available'
    chosen=[pool[i] for i in np.unique(np.linspace(0,len(pool)-1,min(3,len(pool))).round().astype(int))];dest=D/'examples';dest.mkdir(exist_ok=True);metadata=[]
    for r in chosen:
        i=int(np.searchsorted(times,r['available_at']));assert i<len(times) and r['available_at']<=times[i];image=Image.open(r['path']).convert('RGB');overlay=np.array(image);union=np.zeros(overlay.shape[:2],bool)
        for m in r['regions']:
            if m['mask_reliable']:union|=np.asarray(Image.open(D/m['mask_path']))>0
        overlay[union]=(overlay[union]*.55+np.array([255,170,0])*.45).astype(np.uint8);uv,visible=project_scan(raw['ranges'][i],times[i],r['timestamp'],laser,tree('base_link','scan_front_link'),tree('base_link','camera_front_color_optical_frame'),intr,ot,op,.15);px=np.floor(uv[visible]).astype(int);candidate=np.zeros(len(visible),bool);candidate[visible]=union[px[:,1],px[:,0]];fig,ax=plt.subplots(figsize=(9,6));ax.imshow(overlay);keep=visible&~candidate;ax.scatter(uv[keep,0],uv[keep,1],s=8,c='cyan',edgecolors='black',linewidths=.2,label=f'kept outside mask: {keep.sum()}');ax.scatter(uv[candidate,0],uv[candidate,1],s=17,c='yellow',edgecolors='black',linewidths=.4,label=f'mask candidates, kept: {candidate.sum()}');ax.scatter([],[],c='red',marker='x',label='removed: 0 (RGB-D absent)');ax.legend(fontsize=8);ax.set_title(f"job {r['job']}, scan {i}; types: {', '.join(r['classes'])}");ax.axis('off');fig.tight_layout();name=f"job-{r['job']:04d}.png";fig.savefig(dest/name,dpi=150);plt.close(fig);metadata.append(dict(image=name,job=r['job'],scan_index=i,source_timestamp=r['timestamp'],available_at=r['available_at'],scan_timestamp=float(times[i]),candidate_hits=int(candidate.sum()),removed_hits=0,reason='missing registered RGB-D'))
    write(dest/'examples.json',metadata)

def report(stats,s):
    audit=read(D/'build-audit.json');plan=read(D/'selection-audit.json');env=read(D/'image-environment.json');rt=read(D/'image-runtime.json');lines=[]
    for r in stats:lines.append(f"| {r['variant']} | {r['n']}/{r['N']} ({100*r['n']/r['N']:.2f} %) | {r['rmse_position_cm']:.2f} / {r['p95_position_cm']:.2f} | {r['rmse_yaw_deg']:.2f} / {r['p95_yaw_deg']:.2f} | {r['missing']} |")
    text=f'''# Lokalizacija s seznamom predmetov ob zemljevidu

Pilot `lt_changes_0` → `static_0`, ROI `[5.0, -10.8, 13.8, -5.0]` m; veja `lilocbench-filtered-map`. Obstoječa mreža iz `02_tracking/maps/tracked` je **ista za A in B**, brez ponovne gradnje ali prilagajanja. Native [zemljevid](maps/tracked/map.png) / [YAML](maps/tracked/map.yaml) ima ob sebi [objects.json](maps/tracked/objects.json), enak [glavnemu seznamu](objects.json).

## Predmeti ob zemljevidu

Iz {audit['observations']} shranjenih Florence/Qwen/SAM opažanj vseh treh kamer nastane **{audit['object_hypotheses']} hipotez**, od tega **{audit['reliable_positions']}** z zanesljiveje določeno lego, **{audit['reliable_movable']}** premičnih z lego in **{audit['label_conflicts']}** z nasprotujočimi fixed/movable oznakami. Novi Qwen klici: **0**. Gradnja seznama: {audit['wall_s']:.2f} s CPU; {audit['cached_projection_visibilities_verified']} projekcij se ujema s predpomnjeno vidnostjo, vse uporabljene maske imajo preverjen SHA256.

ID označuje prostorsko hipotezo, ne ročno potrjene fizične instance. Imena so poenotena po determinističnih pravilih. Združujejo se iste vrste znotraj 0,6 m od fiksnega sidra; vsi razredni glasovi ostanejo shranjeni. Konflikt fixed/movable pomeni uncertain. Lego daje najbližja sklenjena skupina ≥3 LiDAR zadetkov v originalni maski z dobrim SAM score: največ 15 cm razlike sosedov in 40 cm razpona; uradna kalibracija, odometrijska časovna kompenzacija, mapirne GT lege za koordinatni okvir. To je opažena površina predmeta, ne središče volumna. Za zanesljivo hipotezo so potrebni ≥3 različni časi slik čez ≥0,5 s in omejen raztros. Brez podpore je lega `null`; nepovezljiva opažanja iste vrste so združena v izrecno neprostorski evidenčni skupini. Veliki predmeti se lahko razcepijo v več površinskih hipotez; semantično poenotenje in prostorska bližina nista dokaz identitete.

![Zemljevid s predmeti, celo območje in soba](map-objects.png)

[Opažanja](mapping-observations.csv) · [Revizija gradnje](build-audit.json) · [Hashi mask](mapping-mask-hashes.json).

## Izbira vrst in slikovni pilot

Seznam je izbran iz **zadnje zanesljive ocenjene poze pred časom slike**, propagirane s kolesno odometrijo. Uporabljajo se samo hipoteze movable z zanesljivo lego: največ 8 m oddaljene in v razširjenem kotu sprednje kamere ±70°. Največ tri različne vrste. Florence išče vsako vrsto po celotni sveži sliki; shranjena lega ne omeji okvirja, zato se lahko zazna premaknjen predmet. Konfliktne hipoteze ne dovoljujejo vrste za filtriranje. Vir pose nikoli ne vključuje GT, napake, sobne maske ali uspeha.

Za prvi pilot je uporabljena **sprednja kamera**, lokalne slike skozi **celotno vožnjo**, nominalno pri **1 Hz**; seznam je zgrajen iz vseh treh mapirnih kamer. {plan['image_slots']} časovnih mest, {plan['scheduled']} s primerno pozo in vrstami. Dejanska sveža inferenca: **{s['actual_inference_images']} slik**, efektivno **{s['effective_image_hz']:.3f} Hz** čez celotno vožnjo; mediana/P95 presledka zaključeno obdelanih slik **{s['median_refresh_gap_s']:.3f}/{s['p95_refresh_gap_s']:.3f} s**. Preskoki zaradi negotove poze/praznega seznama niso nadomeščeni s seznamom iz GT. En delavec; ob zasedenosti ne obdeluje čakalne vrste.

Sveža Florence-2 phrase grounding in SAM 2.1 Hiera Small, lokalni modeli, RTX 5090. Originalna maska se ne prenaša na novo RGB sliko. SAM score ≥0,85, ≥80 piksli in ≤80 % površine slike je tehnični prag maske, ne dokaz semantične pravilnosti. Na nov sken se lahko uporabi le časovno kompenzirana projekcija v **izvorno sliko te maske**, največ 0,6 s stare, in šele po zaključku inference. Čas rezultata je `čas_slike + izmerjena_zakasnitev`; prihodnje maske se nikoli ne uporabijo za prejšnji sken. Modela sta naložena in ogreta enkrat.

**Slika → pripravljena 2D maska:** mediana **{s['image_to_2d_mask_median_s']:.3f} s**, P95 **{s['image_to_2d_mask_p95_s']:.3f} s**. Sem sodijo priprava vhoda, grounding, razčlenitev, SAM embedding in maske v CPU RAM; branje/dekodiranje slike, nalaganje, ogrevanje in zapis so izključeni. **Slika → maska, pooblaščena za izločanje z globino: ni na voljo**, ker manjka registrirana RGB-D globina. GPU stenski čas glavnega slikovnega prehoda: {rt['wall_s']:.2f} s; nalaganje {env['model_load_s']:.2f} s, ogrevanje {env['warmup_s']:.2f} s ločeno.

[Načrt s pozo, odometrijo in kratkimi seznami](image-plan.json) · [Revizija izbire](selection-audit.json) · [Dostopnost mask in fallback po skenih](scan-filtering.csv) · [Okolje](image-environment.json).

## Konzervativni globinski pogoj

Lokalno ni registriranih globinskih slik `static_0`; [revizija globine](depth-audit.json). Zaradi dvoma pilot **ohrani vse zadetke**; ne uporablja LiDAR skupine kot nadomestila za neodvisno RGB-D preverjanje. Pri nezanesljivi pozi/maski ali zastarelosti prav tako ostane surovi sken. {s['pose_and_fresh_reliable_2d_mask_scans']} skenov ima primerno pozo in svežo tehnično zanesljivo 2D masko, vendar brez globinskega dovoljenja.

**Izločene točke: {s['removed_lidar_hits']}. Dejansko uporabljen filter: {s['filter_used_scans']}/8982 = 0 %, v primarni sobi 0/478.** To ni negativni preizkus učinkovitosti delujočega RGB-D filtra; preizkušen je konservativni fallback ob manjkajočih podatkih. Za dejanski preizkus izločanja so potrebni časovno usklajene globinske slike, potrjene enote/veljavnost in kalibrirana depth→color registracija.

Ker ta pogoj deterministično zagotavlja nespremenjene skene, so pri pripravi slikovnega načrta ponovno uporabljene časovno predhodne **ocene A**, brez GT stolpcev. To je enakovredno B samo pri tem ničelnem odstranjevanju. B je nato neodvisno predvajal vseh 8982 skenov; preverjena je identičnost vseh ocen in zastavic zanesljivosti A/B. Po kakršnem koli dejanskem izločanju ta bližnjica ne bi bila dovoljena: izbira bi morala slediti sprotnemu stanju B.

## A/B na istih 478 referenčnih pozah

A: isti filtrirani zemljevid + surovi `static_0`; B: isti zemljevid + objektno voden filter s konzervativnim globinskim pogojem. Isto zaporedje vseh 8982 skenov, odometrija, začetni globalni prior, matcher in potrjevanje. Brez ponovne inicializacije ob vstopu v sobo. A je ponovno uporabljen po preverbi hashov mreže/skenov/odometrije in kode/nastavitev; B je izveden v celoti po 120-sken tehničnem preizkusu. Slikovni preizkus je preveril prve tri sveže obdelave pred sobnim poročilom. Pragovi so zapisani pred ocenjevanjem in niso prilagojeni rezultatom.

GT `static_0` in skupna maska sta uporabljena samo v naknadni evalvaciji in izbiri ilustracij. Uspeh: položaj **<10 cm IN zasuk <4°**; manjkajoča ocena je neuspeh. RMSE/P95 sta za razpoložljive ocene istih 478 poz.

| Različica | Uspeh n/N | Položaj RMSE / P95 [cm] | Zasuk RMSE / P95 [°] | Manjkajoče |
|---|---:|---:|---:|---:|
'''+ '\n'.join(lines)+'''

![Primerjava trajektorij](trajectories-ab.png)
![Napake sobe; A in B se prekrivata](errors-room.png)

[CSV povzetek](localization.csv) · [A: vse poze](A-poses.csv) · [B: vse poze](B-poses.csv) · [A: 478 sobnih poz](A-room-poses.csv) · [B: 478 sobnih poz](B-room-poses.csv).

## Primeri mask in LiDAR

Oranžna površina: nova SAM maska. Rumene točke: kandidati v maski, ki **ostanejo ohranjeni**. Cian: ohranjene točke zunaj maske. Rdeča legenda ima **0 odstranjenih točk**; odstranitve niso prikazane lažno. Izvorna slika ostane ista; sken je prvi po dejanski razpoložljivosti maske. Izbor ilustracij v sobi je naknaden in ne vpliva na algoritem.

'''
    for r in read(D/'examples/examples.json'):text+=f"![Sveža maska in ohranjeni zadetki, job {r['job']}](examples/{r['image']})\n\n"
    text+='''## Sklep

**Filtriranje s seznamom v tem pilotu ni izboljšalo lokalizacije: A in B sta identična.** Nominalno osveževanje je 1 Hz, dejanska frekvenca in zakasnitev sta navedeni zgoraj. Glavni razlog za enak rezultat je 0 dovoljenih odstranitev zaradi manjkajoče RGB-D globine. Pilot potrdi sestavo objektno vodenega seznama, izbiro iz ocenjene poze, svežo inferenco in časovno razpoložljivost ter varen surovi fallback; ne potrjuje izboljšanja lokalizacije z dejansko izločenimi objekti.

[Zamrznjeni protokol](protocol.json) · [Preverjanje](validation.json) · [Povzetek](summary.json) · [B replay revizija](replay-audit.json) · [Kode in hashi](source-manifest.json). Skripte: `object_map.py`, `online_plan.py`, `image_worker.py`, `replay.py`, `finish.py`, [validate.py](validate.py). Neodvisno preverjanje CSV in časovne vzročnosti: `OPENBLAS_NUM_THREADS=1 python3 results/21.11.26/04_object_map_localization/validate.py`. Dodatni hashi mapirnih poročil, GT/kamerne kalibracije in uteži so v [manifestu vhodov](additional-input-manifest.json). Veliki maskni vmesni podatki ostanejo lokalno. Ni novih Qwen klicev in ni nadaljnjega prilagajanja ali širjenja pilota.
'''
    (D/'README.md').write_text(text)
if __name__=='__main__':finish()
