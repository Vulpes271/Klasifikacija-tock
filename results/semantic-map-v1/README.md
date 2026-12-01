# Semantični zemljevid v1 — lt_changes_0

Obnovljeno po ponovitvi vseh **386 neuspešnih slik**. Vseh **6565 izbranih slik pri 5 Hz** ima zdaj tehnično veljavno Qwenovo razvrstitev. Prejšnjih **6179 veljavnih odgovorov** je ostalo nespremenjenih. [Primerjava pred/po in razlogi](recovery/README.md).

Celotna vožnja: **6540 skenov**, vse tri kamere, **5282883 veljavnih LiDAR-zadetkov**. Geometrija, ID-ji, izrez, merilo in orientacija so ohranjeni.

![Primerjava celotnih zemljevidov](comparison-whole.png)

| Razred | Zadetki | Celice |
|---|---:|---:|
| fixed | 267687 | 190 |
| movable | 29932 | 44 |
| uncertain | 4985264 | 40823 |

Celice so 5 × 5 cm. fixed je zelen, movable rdeč, uncertain vijoličen; prosto in neopaženo ozadje sta nevtralna. Mešana celica je uncertain; vložene točke kažejo gotove posamezne zadetke. Konflikt, manjkajoča maska in premalo podpore ostanejo uncertain. Gotov zadetek potrebuje eksplicitno podporo vseh vidnih kamer in vsaj dve različni opazovanji (kamera, čas slike) v celici.

Filter izpusti **29932 celih žarkov** in ponovi isto LiDAR-integracijo. Za izpuščenimi žarki ne vriše prostega prostora. Obnovljena izvirna mreža ima **0 razlik** od osnove. Zgodovinska trikamerni in tracked filter ostajata primerjalni osnovi.

## Povečave

### office chair

![Fotografija s SAM masko in projiciranimi zadetki](examples/1-chair/photo-mask-hits.png)

![Iste koordinate na zemljevidih](examples/1-chair/maps-comparison.png)

Razredi zadetkov v izbrani maski: fixed 0, movable 6, uncertain 97. Na še zasedenih celicah ostane 75 teh zadetkov; negotovost ni šteta kot uspešna odstranitev.

### The box

![Fotografija s SAM masko in projiciranimi zadetki](examples/2-boxes/photo-mask-hits.png)

![Iste koordinate na zemljevidih](examples/2-boxes/maps-comparison.png)

Razredi zadetkov v izbrani maski: fixed 0, movable 3, uncertain 214. Na še zasedenih celicah ostane 186 teh zadetkov; negotovost ni šteta kot uspešna odstranitev.

### The wall

![Fotografija s SAM masko in projiciranimi zadetki](examples/3-fixed-structure/photo-mask-hits.png)

![Iste koordinate na zemljevidih](examples/3-fixed-structure/maps-comparison.png)

Razredi zadetkov v izbrani maski: fixed 105, movable 0, uncertain 179. Na še zasedenih celicah ostane 152 teh zadetkov; negotovost ni šteta kot uspešna odstranitev.

## Izguba geometrije in numerični sloj

![Izguba celic s fixed dokazom](fixed-evidence-loss-comparison.png)

Novi filter izgubi 0 prej zasedenih celic s fixed dokazom; zgodovinski trikamerni Qwen 98, tracked 629. [Koordinate](lost-fixed-evidence-cells.csv). Fixed je oznaka modela, ne neodvisna potrditev dejanske stalnosti.

[Prenesi cell-layer.npz](cell-layer.npz) · [shema](cell-schema.json) · [tabela zadetkov in celic](class-counts.csv) · [preverjanje](validation.json). Arhiv vsebuje 11 standardnih NPY polj: razrede in opaženost celic, števila zadetkov po razredih, podporo fixed/movable ter obe mreži zasedenosti, log-odds in known. Vsa polja so brezizgubno prebrana nazaj in primerjana z lokalnimi izračuni. NumPy: `np.load('cell-layer.npz')`. SHA256: `d5c9eb1ee49f5d1e0ca94b225dfefc2e7312db3aaaaf362d3b8386f8f357d045`.

[Pred/po, iste tri povečave in popravljen primer pri 1:08,4](recovery/README.md). Majhne komponente so le približek šuma. Lokalni video je zamenjan z novo različico na obnovljenem zemljevidu. [Preverjena sličica pri 1:08,4](recovery/video-frame-68.4.png) · [dokaz zamenjave](recovery/video-refresh-validation.json). Neodvisni slikovni Assay ni na voljo in ni štet kot uspešen.

Vir podatkov: LILocBench, Trekel et al., IROS 2025; CC BY-NC-SA 4.0, kot je navedeno v obstoječi dokumentaciji projekta.

## Primerjava z osnovnim okoljem

[Skupna slika: lt_changes_0, static_0 in mapping](reference-comparison/README.md). Isti izrez, merilo in koordinatni okvir.
