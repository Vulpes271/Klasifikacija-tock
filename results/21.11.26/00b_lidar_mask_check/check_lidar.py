"""CPU-only filtering check on the timing benchmark's exact ten scan IDs.

Reuses saved masks and the established odometry-compensated projection. Does not
load inference models, estimate poses, download RGB-D, or replace missing RGB-D
with an inferred LiDAR foreground cluster.
"""
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image
import yaml

D = Path(__file__).resolve().parent
ROOT = D.parents[2]
TIMING = D.parent / '00_florence_sam_timing'
sys.path.insert(0, str(ROOT))
from llm_object_classifier.box_segmentation import digest
from llm_object_classifier.grounding_common import freeze
from llm_object_classifier.localization_pilot import pose_table, project_scan, transform_tree

CAMERAS = ['camera_front', 'camera_left', 'camera_right']


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def csvwrite(path, rows):
    with Path(path).open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def box_hits(uv, visible, regions):
    removed = np.zeros(len(visible), bool)
    for r in regions:
        x0, y0, x1, y1 = r['bbox_xyxy']
        removed |= (visible & (uv[:, 0] >= x0) & (uv[:, 0] < x1)
                    & (uv[:, 1] >= y0) & (uv[:, 1] < y1))
    return removed


def mask_hits(uv, visible, masks):
    removed = np.zeros(len(visible), bool)
    pixels = np.floor(uv[visible]).astype(int)
    selected = np.zeros(len(pixels), bool)
    for mask in masks:
        selected |= mask[pixels[:, 1], pixels[:, 0]]
    removed[visible] = selected
    return removed


def depth_guard(candidates, reliable_rgbd_at_hit=None, depth_matches_object=None):
    """Fail closed: remove only independently verified object-depth matches.

    Arrays, when supplied, must be aligned to original beam IDs and already
    incorporate calibrated registration, timestamp validity and depth quality.
    Missing arrays cannot authorize removing even one ray.
    """
    if reliable_rgbd_at_hit is None or depth_matches_object is None:
        return np.zeros_like(candidates)
    assert reliable_rgbd_at_hit.shape == candidates.shape
    assert depth_matches_object.shape == candidates.shape
    return candidates & reliable_rgbd_at_hit & depth_matches_object


def depth_inventory():
    folders = []
    for base in [ROOT / 'data', ROOT / 'results']:
        for path in base.rglob('depth'):
            if path.is_dir() and 'static_0' in path.parts:
                images = [str(p.relative_to(ROOT)) for p in path.rglob('*')
                          if p.is_file() and p.suffix.lower() in {'.png', '.npy', '.npz', '.tiff', '.tif', '.exr'}]
                folders.append(dict(path=str(path.relative_to(ROOT)), images=images))
    return folders


def preflight():
    cfg = read(TIMING / 'protocol.json')
    records = {(r['sample'], r['camera']): r
               for r in read(TIMING / 'detections.json') if r['mode'] == 'three'}
    folder = ROOT / 'data/lilocbench-pilot/static_0'
    calibration = folder / 'transformations.yaml'
    odometry = folder / 'dingo_velocity_controller/odom.txt'
    rawfile = ROOT / 'data/lilocbench-filtered-map/static_0/raw.npz'
    raw = dict(np.load(rawfile))
    laser = read(rawfile.with_suffix('.json'))['laser']
    tree = transform_tree(yaml.safe_load(calibration.read_text()))
    ot, op, _ = pose_table(odometry)
    max_gap = read(ROOT / 'configs/lilocbench-pilot.json')['pose_max_gap']
    cameras = {}
    hashes = {str(p.relative_to(ROOT)): digest(p)
              for p in [TIMING / 'protocol.json', TIMING / 'detections.json',
                        rawfile, rawfile.with_suffix('.json'), calibration, odometry,
                        ROOT / 'llm_object_classifier/localization_pilot.py']}
    for c in CAMERAS:
        choices = [folder / c / 'color/intrinsics.yaml',
                   TIMING / 'inputs/static_0' / c / 'color/intrinsics.yaml',
                   ROOT / 'data/lilocbench-reverse-pair-audit/static_0' / c / 'color/intrinsics.yaml']
        path = next(p for p in choices if p.exists())
        hashes[str(path.relative_to(ROOT))] = digest(path)
        cameras[c] = dict(intrinsics=yaml.safe_load(path.read_text()),
                          extrinsic=tree('base_link', c + '_color_optical_frame'))
    prepared = []
    for sample in cfg['samples']:
        i = sample['scan_index']
        assert raw['times'][i] == sample['scan_timestamp']
        frames = []
        for f in sample['frames']:
            path = ROOT / f['path']
            assert digest(path) == f['image_sha256']
            hashes[f['path']] = digest(path)
            image = Image.open(path).convert('RGB')
            r = records[(sample['sample'], f['camera'])]
            assert f['timestamp'] == r['image_timestamp']
            files = sorted((TIMING / 'masks' / f"three-{sample['sample']:02d}-{f['camera']}").glob('*.png'))
            assert len(files) == len(r['regions']), 'Local SAM masks missing'
            masks = []
            for p, region in zip(files, r['regions']):
                mask = np.asarray(Image.open(p)) > 0
                assert mask.shape == (image.height, image.width)
                assert mask.sum() == region['mask_area_pixels']
                hashes[str(p.relative_to(ROOT))] = digest(p)
                masks.append(mask)
            frames.append(dict(frame=f, image=image, masks=masks, regions=r['regions']))
        prepared.append((sample, frames))
    inventory = depth_inventory()
    # This small test intentionally uses local data only. Never silently ignore
    # newly present depth images or pretend unregistered depth is reliable.
    if any(d['images'] for d in inventory):
        raise RuntimeError('Local RGB-D was found: establish calibrated registration, units and reliability before using the third variant')
    freeze(D / 'protocol.json', dict(source_timing_commit='01c738fc1f4c7f764b391d5933755178232fe07b',
        mentor_summary_commit='8a4aec9beebfaf51157a983c291c5bbc17b3c0ef',
        scans=[dict(sample=s['sample'], scan_index=s['scan_index'], timestamp=s['scan_timestamp']) for s, _ in prepared],
        camera_order=CAMERAS, masks_mode='three; exactly the stored 94 masks from timing benchmark',
        bbox_rule='visible calibrated float UV inside [x0,x1) x [y0,y1); union of boxes',
        sam_rule='floor visible UV to native pixel; union of unmodified SAM masks, no erosion and no forced bbox intersection',
        rgbd_rule='SAM candidate AND reliable independent RGB-D observation AND verified object-depth match; missing/uncertain => keep',
        rgbd_status='missing_local_rgbd', depth_inventory=inventory, new_downloads=0,
        missing_rgbd_requirements=['timestamp-matched static_0 depth images', 'depth units and validity/confidence',
            'depth intrinsics and depth-to-color registration with verification at LiDAR hit pixels'],
        projection='unchanged localization_pilot.project_scan; official extrinsics, plumb_bob, per-beam wheel-odometry compensation',
        projection_cache='No exact static_0 UV cache exists for these 30 pairs; reuse established function and compute each projection once',
        maximum_pose_interpolation_gap_s=max_gap, fusion='OR by original beam ID; no cross-camera duplicate counts',
        timing='one CPU pass; calibration, images, mask reads and plotting excluded; projection shared by variants; no inference or pose estimation',
        code_sha256=digest(Path(__file__)), input_sha256=hashes))
    return raw, laser, tree('base_link', 'scan_front_link'), cameras, ot, op, max_gap, prepared


def run():
    assert not (D / 'per_scan.csv').exists(), 'Completed test: reuse outputs rather than remeasure'
    raw, laser, base_scan, cameras, ot, op, max_gap, prepared = preflight()
    scans, by_camera, beams, plot_data = [], [], [], {}
    nbeams = raw['ranges'].shape[1]
    for sample, frames in prepared:
        i = sample['scan_index']
        ranges = raw['ranges'][i]
        good = np.isfinite(ranges) & (ranges > laser['range_min']) & (ranges < laser['range_max'])
        boxes = np.zeros(nbeams, np.uint8)
        masks = np.zeros(nbeams, np.uint8)
        visible_bits = np.zeros(nbeams, np.uint8)
        projection_s = bbox_s = mask_s = guard_s = 0.
        begin = time.perf_counter()
        for ci, item in enumerate(frames):
            f = item['frame']; c = f['camera']; cal = cameras[c]
            tick = time.perf_counter()
            uv, visible = project_scan(ranges, sample['scan_timestamp'], f['timestamp'], laser,
                                      base_scan, cal['extrinsic'], cal['intrinsics'], ot, op, max_gap)
            pt = time.perf_counter() - tick
            tick = time.perf_counter()
            br = box_hits(uv, visible, item['regions'])
            boxes |= br.astype(np.uint8) << ci
            bt = time.perf_counter() - tick
            tick = time.perf_counter()
            mr = mask_hits(uv, visible, item['masks'])
            masks |= mr.astype(np.uint8) << ci
            mt = time.perf_counter() - tick
            tick = time.perf_counter()
            dr = depth_guard(mr)
            dt = time.perf_counter() - tick
            assert not dr.any()
            visible_bits |= visible.astype(np.uint8) << ci
            projection_s += pt; bbox_s += bt; mask_s += mt; guard_s += dt
            by_camera.append(dict(sample=sample['sample'], scan_index=i, camera=c,
                scan_timestamp=sample['scan_timestamp'], image_timestamp=f['timestamp'],
                image_minus_scan_s=f['timestamp']-sample['scan_timestamp'],
                visible_hits=int(visible.sum()), regions=len(item['regions']),
                bbox_removed=int(br.sum()), sam_removed=int(mr.sum()), sam_rgbd_removed=int(dr.sum()),
                rgbd_status='missing_local_rgbd', projection_s=pt, bbox_filter_s=bt,
                sam_filter_s=mt, rgbd_guard_s=dt))
            plot_data[(sample['sample'], c)] = dict(image=item['image'], uv=uv, visible=visible,
                                                    boxes=br, masks=mr, depth=dr, regions=item['regions'])
        tick = time.perf_counter()
        bbox = boxes != 0
        sam = masks != 0
        guarded = depth_guard(sam)
        fusion_s = time.perf_counter() - tick
        wall_s = time.perf_counter() - begin
        counts = dict(bbox_removed=int(bbox.sum()), sam_removed=int(sam.sum()), sam_rgbd_removed=int(guarded.sum()))
        percam = by_camera[-3:]
        scans.append(dict(sample=sample['sample'], scan_index=i, scan_timestamp=sample['scan_timestamp'],
            valid_hits=int(good.sum()), visible_unique_hits=int((visible_bits != 0).sum()), **counts,
            bbox_kept=int((good & ~bbox).sum()), sam_kept=int((good & ~sam).sum()),
            sam_rgbd_kept=int((good & ~guarded).sum()),
            bbox_only_removed=int((bbox & ~sam).sum()), sam_only_removed=int((sam & ~bbox).sum()),
            duplicate_camera_bbox_hits=sum(r['bbox_removed'] for r in percam)-counts['bbox_removed'],
            duplicate_camera_sam_hits=sum(r['sam_removed'] for r in percam)-counts['sam_removed'],
            rgbd_status='missing_local_rgbd', depth_candidates_preserved=int(sam.sum()),
            projection_s=projection_s, bbox_filter_s=bbox_s, sam_filter_s=mask_s,
            rgbd_guard_s=guard_s, fusion_s=fusion_s,
            bbox_projection_filter_s=projection_s+bbox_s+fusion_s,
            sam_projection_filter_s=projection_s+mask_s+fusion_s,
            sam_rgbd_projection_filter_s=projection_s+mask_s+guard_s+fusion_s,
            all_variants_wall_s=wall_s))
        for b in range(nbeams):
            beams.append(dict(sample=sample['sample'], scan_index=i, beam_index=b, raw_beam_id=i*nbeams+b,
                valid_lidar=bool(good[b]), range_m=float(ranges[b]) if np.isfinite(ranges[b]) else '',
                visible_camera_bits=int(visible_bits[b]), bbox_camera_bits=int(boxes[b]), sam_camera_bits=int(masks[b]),
                bbox_removed=bool(bbox[b]), sam_removed=bool(sam[b]), sam_rgbd_removed=bool(guarded[b])))
    csvwrite(D / 'per_scan.csv', scans)
    csvwrite(D / 'per_camera.csv', by_camera)
    csvwrite(D / 'per_beam.csv', beams)
    make_plots(plot_data)
    stats = dict(samples=10, cameras=3, lidar_beams_per_scan=nbeams,
        valid_hits=sum(r['valid_hits'] for r in scans),
        bbox_removed=sum(r['bbox_removed'] for r in scans), sam_removed=sum(r['sam_removed'] for r in scans),
        sam_rgbd_removed=sum(r['sam_rgbd_removed'] for r in scans),
        duplicate_camera_bbox_hits=sum(r['duplicate_camera_bbox_hits'] for r in scans),
        duplicate_camera_sam_hits=sum(r['duplicate_camera_sam_hits'] for r in scans),
        rgbd_status='missing_local_rgbd')
    for key in ['projection_s', 'bbox_filter_s', 'sam_filter_s', 'rgbd_guard_s', 'fusion_s',
                'bbox_projection_filter_s', 'sam_projection_filter_s', 'sam_rgbd_projection_filter_s']:
        values = [r[key] for r in scans]
        stats[key+'_median'] = float(np.median(values))
        stats[key+'_p95'] = float(np.percentile(values, 95))
    write(D / 'summary.json', stats)
    validate(scans, by_camera, beams)
    report(stats, scans)
    print(json.dumps(stats, indent=2))


def make_plots(data):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    dest = D / 'examples'; dest.mkdir(exist_ok=True)
    # Fixed IDs, not chosen for an apparent filtering improvement.
    for sample in [0, 4, 9]:
        item = data[(sample, 'camera_front')]
        fig, axes = plt.subplots(1, 3, figsize=(18, 5.3), sharex=True, sharey=True)
        uv = item['uv']; visible = item['visible']
        for ax, key, title in zip(axes, ['boxes', 'masks', 'depth'],
                                 ['Bounding boxes', 'SAM masks', 'SAM + RGB-D (missing: keep)']):
            ax.imshow(item['image'])
            for r in item['regions']:
                x0, y0, x1, y1 = r['bbox_xyxy']
                ax.add_patch(Rectangle((x0, y0), x1-x0, y1-y0, fill=False, edgecolor='yellow', lw=.7))
            removed = item[key]
            keep = visible & ~removed
            ax.scatter(uv[keep, 0], uv[keep, 1], s=9, c='#00ffff', edgecolors='black', linewidths=.3, label=f'kept: {keep.sum()}')
            ax.scatter(uv[removed, 0], uv[removed, 1], s=19, c='#ff0033', marker='x', linewidths=1.1, label=f'removed: {removed.sum()}')
            ax.set(title=title, xlim=(0, item['image'].width), ylim=(item['image'].height, 0))
            ax.legend(loc='upper right', fontsize=8)
            ax.set_axis_off()
        fig.suptitle(f'static_0 sample {sample}: same front view / original LiDAR beam IDs', fontsize=13)
        fig.tight_layout()
        fig.savefig(dest / f'sample-{sample:02d}-front.png', dpi=150)
        plt.close(fig)


def validate(scans, by_camera, beams):
    assert len(scans) == 10 and len(by_camera) == 30 and len(beams) == 8110
    assert len({b['raw_beam_id'] for b in beams}) == len(beams)
    popcount = np.array([i.bit_count() for i in range(8)])
    for row in scans:
        selected = [b for b in beams if b['sample'] == row['sample']]
        assert all(not b['sam_rgbd_removed'] for b in selected)
        for key in ['bbox', 'sam']:
            assert sum(b[key+'_removed'] for b in selected) == row[key+'_removed']
            assert row[key+'_kept']+row[key+'_removed'] == row['valid_hits']
            duplicates = sum(max(0, int(popcount[b[key+'_camera_bits']])-1) for b in selected)
            assert duplicates == row['duplicate_camera_'+key+'_hits']
            assert all(not b[key+'_removed'] or b['valid_lidar'] for b in selected)
    # Guard must keep a wall/uncertain sample even when it is inside a SAM mask.
    cand = np.ones(3, bool)
    assert not depth_guard(cand).any()
    gated = depth_guard(cand, np.array([True, True, False]), np.array([True, False, True]))
    assert gated.tolist() == [True, False, False]
    write(D / 'validation.json', dict(passed=True, samples=10, camera_scan_pairs=30,
        unique_original_beam_ids=8110, fused_counts_reconstructed_from_beam_bits=True,
        invalid_beams_never_removed=True, missing_and_uncertain_depth_keeps_hits=True,
        no_depth_claims_without_rgbd=True, models_run=0, localization_runs=0))


def report(stats, scans):
    def ms(key):
        return f"{1000*stats[key+'_median']:.3f} / {1000*stats[key+'_p95']:.3f}"
    rows = '\n'.join(f"| {r['sample']} | {r['scan_index']} | {r['valid_hits']} | {r['bbox_removed']} | {r['sam_removed']} | {r['sam_rgbd_removed']} |"
                     for r in scans)
    text = f'''# Mini preizkus izločanja LiDAR zadetkov

Istih **10 skenov `static_0`** kot v [časovnem testu](../00_florence_sam_timing/protocol.json), po **tri kamere**. Uporabljenih je vseh **94 lokalnih SAM mask** iz načina `three` ter isti shranjeni grounding okvirji in RGB posnetki. Brez novih modelskih klicev, prenosov podatkov, novih razredov ali izračuna poze.

## Primerjava odstranjevanja

| Vzorec | Scan index | Veljavni zadetki | Izločeni: okvir | Izločeni: SAM | Izločeni: SAM + RGB-D |
|---|---:|---:|---:|---:|---:|
{rows}
| **Skupaj** | | **{stats['valid_hits']}** | **{stats['bbox_removed']}** | **{stats['sam_removed']}** | **{stats['sam_rgbd_removed']}** |

[CSV po skenih](per_scan.csv) · [CSV po kamerah](per_camera.csv) · [CSV po izvornih LiDAR žarkih](per_beam.csv).

Kamere se združijo z logičnim OR na **izvornih ID-jih žarkov**, zato se vsak zadetek istega skena šteje največ enkrat. Od vsote števil po kamerah je pri okvirjih odštetih {stats['duplicate_camera_bbox_hits']} podvojenih pogledov, pri SAM pa {stats['duplicate_camera_sam_hits']}. Invalidni dosegi se ne štejejo med veljavne in niso odstranjeni. Enako mesto iz različnih skenov pomeni različna surova zadetka.

Okvir uporabi vidne UV koordinate znotraj native pravokotnika; SAM uporabi originalno masko v `floor(UV)` pikslu, brez erozije ali vsiljenega preseka z okvirjem. SAM maska lahko sega izven okvirja, zato njena množica odstranitev ni vnaprej prisiljena v podmnožico bbox. To ni preverjanje semantične pravilnosti zaznav.

## RGB-D: podatki manjkajo, zadetki ostanejo

Lokalni pregled vseh `static_0` map pod `data/` in `results/` **ni našel nobene mape z globinskimi slikami**. V arhivskem indeksu globina obstaja, vendar ni lokalno izluščena in ni bila prenesena za ta test. Zato ni mogoče preveriti registrirane globine predmeta, njene enote, časovne veljavnosti in negotovosti. Manjkajo globinske slike, preverjene enote/veljavnost ter kalibrirana depth→color registracija na mestu LiDAR projekcije.

Tretja različica pravilno **ohrani vseh {stats['valid_hits']} veljavnih zadetkov**. Njena ničelna odstranitev je izveden konservativni fallback ob manjkajoči globini, **ne dokaz kakovosti RGB-D filtra**. Ni uporabljena LiDAR skupina po razdalji kot nadomestilo za RGB-D. Pri morebitni bodoči dobavi globine so za odstranitev potrebni SAM kandidat, zanesljiva neodvisna globina in ujemanje z globino predmeta; negotovost vedno ohrani zadetek. Funkcijski test posebej preveri ohranitev negotovega ali globljega zadetka, a dejanska registracija RGB-D tukaj ni preizkušena.

## Dodaten čas na sken, vse tri kamere [ms]

| Korak | Mediana / P95 |
|---|---:|
| Projekcija LiDAR → tri kamere | {ms('projection_s')} |
| Samo filtriranje po okvirjih | {ms('bbox_filter_s')} |
| Samo filtriranje po SAM | {ms('sam_filter_s')} |
| Preverjanje RGB-D fallbacka | {ms('rgbd_guard_s')} |
| Projekcija + okvirji + združevanje | {ms('bbox_projection_filter_s')} |
| Projekcija + SAM + združevanje | {ms('sam_projection_filter_s')} |
| Projekcija + SAM + RGB-D fallback + združevanje | {ms('sam_rgbd_projection_filter_s')} |

En kratek CPU prehod, N=10; P95 uporablja linearno interpolacijo. Ponovno je uporabljena obstoječa funkcija `localization_pilot.project_scan`: uradne ekstrinzike/intrinzike in časovna kompenzacija posameznega žarka s kolesno odometrijo, brez GT. Za točnih 30 parov slik in skenov ni shranjenega UV predpomnilnika, zato je vsaka projekcija izračunana enkrat in deljena med različicami. Pri meritvi so kalibracija in maske že v RAM; branje/dekodiranje datotek, priprava, risanje in CSV zapis so izključeni. Po kamerah je merjena tudi razlika `image_minus_scan_s`. Čas RGB-D vrstice meri samo fallback, ne registracije globine, ki ni na voljo. Prištete čase združevanja vrsticam ni treba šteti dvakrat. Časov tega CPU testa ne seštevamo s percentili prejšnje GPU meritve v nov percentil celotnega sistema.

## Primeri

Modro: ohranjeni projicirani zadetki; rdeče: odstranjeni. Rumeno so native okvirji. V vsakem primeru so tri različice istega sprednjega pogleda; številke v glavni tabeli so združene čez **vse tri kamere**. Vzorci 0, 4 in 9 so izbrani vnaprej. Pri srednjem primeru je vidno pohištvo s steno v ozadju; brez RGB-D ali ročnih oznak ne trdimo, da vemo, kateri zadetki so prava stena in kateri predmet. Primer prikazuje razliko odločitev, ne potrjene ohranitve stene.

![Vzorec 0](examples/sample-00-front.png)
![Vzorec 4: predmet in vidna stena v ozadju](examples/sample-04-front.png)
![Vzorec 9](examples/sample-09-front.png)

[Protokol s hashi mask in drugih vhodov](protocol.json) · [Preverjanje](validation.json) · [Povzetek JSON](summary.json) · [Koda](check_lidar.py). Vse maske so preverjene glede števila, dimenzij in površine v shranjenih rezultatih ter popisane s SHA256.

**Sklep:** primerjava pokaže razlike v izločanju po okvirju in maski na teh desetih skenih. RGB-D del ostane nepreizkušen zaradi manjkajočih podatkov; izveden in preverjen je le varni fallback. To je **preizkus filtriranja, brez ocene izboljšanja lokalizacije**. [Izpis časov za mentorja](../00_florence_sam_timing/SUMMARY_SL.md) ostane že objavljen v ločenem commitu.

Izvedba: `OPENBLAS_NUM_THREADS=1 python3 results/21.11.26/00b_lidar_mask_check/check_lidar.py`. Zaključenega merjenega prehoda ne ponavlja. Vhodne slike in maske ostanejo v lokalnih mapah časovnega testa.
'''
    (D / 'README.md').write_text(text)


if __name__ == '__main__':
    run()
