# Semantični zemljevid v1 — lt_changes_0

Celotna vožnja: **6.540 skenov**, vse tri kamere, **5.282.883 veljavnih LiDAR-zadetkov**. Ponovno uporabljene shranjene Qwenove oznake in maske SAM2; brez nove inference ali lokalizacije.

![Primerjava celotnih zemljevidov](comparison-whole.png)

| Razred | Zadetki | Celice |
|---|---:|---:|
| fixed | 259190 | 165 |
| movable | 28996 | 40 |
| uncertain | 4994697 | 40852 |

Celice so 5 × 5 cm. Vsi PNG-ji iste vrste imajo isti izrez, merilo, orientacijo in uradni GT koordinatni okvir. Semantika: fixed zeleno, movable rdeče, uncertain vijolično; nevtralno ozadje prikazuje prosto/neznano. Mešana celica je uncertain; vložene zelene/rdeče pike pokažejo prisotne gotove zadetke. Zato sta imenovalca zadetkov in celic ločena.

Gotov zadetek potrebuje eksplicitno maskno podporo vidnih kamer in najmanj dve različni opazovanji (kamera, čas slike) v celici. Konflikt fixed/movable, manjkajoča maska ali premalo podpore pomeni uncertain. **4.388** veljavnih zadetkov nima mapirne poze; njihovi ID-ji so ohranjeni v zasebnem izvozu, koordinate so NaN.

Novi filter izpusti **28.996 celih žarkov** in znova uporabi isto LiDAR-integracijo; za izpuščenim žarkom ne vriše prostega prostora. Ponovno zgrajena nefiltrirana mreža ima **0 razlik** od osnove. Izbrana stol in škatla ostaneta delno prisotna; negotovost ni preimenovana v uspešno odstranitev.

## Povečave s fotografijami

### office chair

![Fotografija s SAM masko in projiciranimi zadetki](examples/1-chair/photo-mask-hits.png)

![Iste koordinate na zemljevidih](examples/1-chair/maps-comparison.png)

Cian krogi na zemljevidih so isti zadetki kot v izbrani maski. Razredi zadetkov v maski: fixed 0, movable 6, uncertain 97. Na po filtriranju še zasedenih celicah ostane 75 teh zadetkov.

### The box

![Fotografija s SAM masko in projiciranimi zadetki](examples/2-boxes/photo-mask-hits.png)

![Iste koordinate na zemljevidih](examples/2-boxes/maps-comparison.png)

Cian krogi na zemljevidih so isti zadetki kot v izbrani maski. Razredi zadetkov v maski: fixed 0, movable 3, uncertain 214. Na po filtriranju še zasedenih celicah ostane 186 teh zadetkov.

### The wall

![Fotografija s SAM masko in projiciranimi zadetki](examples/3-fixed-structure/photo-mask-hits.png)

![Iste koordinate na zemljevidih](examples/3-fixed-structure/maps-comparison.png)

Cian krogi na zemljevidih so isti zadetki kot v izbrani maski. Razredi zadetkov v maski: fixed 112, movable 0, uncertain 172. Na po filtriranju še zasedenih celicah ostane 152 teh zadetkov.

## Izguba geometrije

![Izgubljene celice s fixed dokazom](fixed-evidence-loss-comparison.png)

Novi filter izgubi 0 prej zasedenih celic s fixed dokazom, stari trikamerni Qwen 95, različica s sledenjem 594. [Vseh 689 koordinat](lost-fixed-evidence-cells.csv). Fixed je oznaka modela, ne neodvisen dokaz stalne geometrije.

## Numerični sloj celic

[Prenesi cell-layer.npz](cell-layer.npz) · [shema](cell-schema.json) · [tabela](class-counts.csv) · [preverjanje](validation.json). Arhiv vsebuje 11 standardnih NPY polj: razrede in opaženost celic, števila zadetkov po razredih, podporo fixed/movable ter obe mreži zasedenosti, log-odds in known. Vsa polja so brezizgubno prebrana nazaj in primerjana z lokalnimi izračuni. Običajen bralnik NumPy: `np.load('cell-layer.npz')`. SHA256: `df2c20933107541bebc5bb1c9fdca213033e37d65a1b9aceabe739ab05389d9d`.

Neodvisni slikovni eval Assay ni na voljo zaradi manjkajočih orodij; ni štet kot uspešno preverjanje. Numerične/projekcijske kontrole so uspešne. Lokalizacija z utežmi in odometrijo je naslednja faza.

Vir podatkov: LILocBench, Trekel et al., IROS 2025; CC BY-NC-SA 4.0, kakor je navedeno v obstoječi dokumentaciji projekta.
