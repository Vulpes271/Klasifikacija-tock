# Semantic map v2 — lt_changes_0

[Primerjava celotnega zemljevida](comparison-whole.png) · [Lokalizacijske poti](localization-trajectories.png) · [Tabela](paired-comparison.csv) · [Vsi podrobni rezultati](localization-comparison.csv)

## Gradnja in razlog za spremembo

V1 po vsaki meritvi nasiči log-odds na ±5, zato lahko pozne meritve preglasijo mnogo starejših. V2 najprej zbere en hit/free glas na celico in sken (zadetek ima prednost znotraj skena), nato sešteje vse dokaze. Doda minimalno časovno podporo in odstrani drobne ter kratke šibke komponente. Parametri so zamrznjeni v build-protocol.json pred lokalizacijo. static_0 in mapping ne sodelujeta pri gradnji ali izbiri parametrov.

Drobne komponente (≤3 celice): **256 → 6**; zasedene celice **9970 → 9248**. 2879 prej zasedenih celic ni več zasedenih, 2157 drugih je na novo zasedenih. Odstranjena šibka zasedenost postane neznana; prosto stanje zahteva izmerjen prehod žarka. Za izločene movable žarke se prosti prostor ne integrira.

To ni popolno odstranjevanje premičnih predmetov. Večji časovno obstojni predmeti in deli, povezani s steno, lahko ostanejo. Zaščitenih je vseh 10 prej zasedenih celic z agregatnim razredom fixed, vendar izgine tudi **1958** prej zasedenih celic s katerimkoli fixed-mask glasom. Ta šibkejši glas je pogosto v konfliktu in ni resnica o stalnosti. Post-build referenčni pregled (reference-geometry.csv) pokaže tudi izgubo ujemanja s stalno geometrijo: referenčne celice z zadetkom do 10 cm 5531 → 5032; odvečne zasedene celice v referenčnem prostem prostoru 2830 → 2583. Zato manj pik ne pomeni avtomatično boljše geometrije. static_0 referenca ni certificirano prazna in vsebuje osnovno pohištvo.

## Lokalizacija

Nespremenjeni obstoječi matcher; isti surovi skeni, enaki indeksi, merjena odometrija in nastavitve za oba zemljevida. V1 wheel rezultat je ponovno uporabljen samo ob identičnih hashih zemljevida, skenov in kode. Ostalo je novo. Trije sledilni načini obdelajo vseh 8982/6540 skenov, globalni način pa vnaprej izbran vzorec neodvisnih inicializacij (ne vseh skenov). Za static_0 je primarna ocena zamrznjeno obiskano območje V1, za lt_changes_0 vsi veljavni GT; slednji uporablja lastni zemljevid in ni neodvisen test. Ločeno so v tabeli tudi vsi GT in soba. GT je pri lokalizaciji namenjen samo oceni napake.

Uspeh: odmik <10 cm in kot <4°; globalna inicializacija zahteva še sprejem matcherja. Manjkajoča ocena šteje kot neuspeh; P95 vključuje napačne razpoložljive ocene, manjke navaja podrobna tabela.

| Vožnja | Način | N | V1 uspeh % | V2 uspeh % | Razlika o.t. | V2 P95 m | V2 P95 ° |
|---|---|---:|---:|---:|---:|---:|---:|
| static_0 | global | 82 | 47.56 | 47.56 | 0.00 | 12.97 | 179.81 |
| static_0 | wheel_odometry | 6748 | 74.02 | 75.59 | 1.57 | 3.93 | 7.54 |
| static_0 | zero_motion | 6748 | 56.02 | 71.80 | 15.78 | 9.84 | 86.14 |
| static_0 | confirmed | 6748 | 65.46 | 76.70 | 11.25 | 3.93 | 6.39 |
| lt_changes_0 | global | 80 | 56.25 | 87.50 | 31.25 | 4.31 | 6.16 |
| lt_changes_0 | wheel_odometry | 6534 | 78.22 | 95.32 | 17.10 | 0.07 | 3.57 |
| lt_changes_0 | zero_motion | 6534 | 62.50 | 88.23 | 25.73 | 1.59 | 55.71 |
| lt_changes_0 | confirmed | 6534 | 67.31 | 95.26 | 27.95 | 0.07 | 3.58 |

## Numerični izvoz in preverjanje

[cells.npz](cells.npz) vsebuje occupancy, časovne podpore in razloge ter ohranjene semantične celične razrede/števce. [hit-geometry.npz](https://github.com/Vulpes271/Klasifikacija-to-k/blob/lilocbench-filtered-map/results/semantic-map-v2/hit-geometry.npz) ohrani vseh 5,282,883 ID-jev in geometrijske razloge; koordinate in prvotni razredi se pridružijo po ID iz nespremenjenega semantic-map-v1 izvoza. Shema je v schema.json. [localization-poses.csv.gz](https://github.com/Vulpes271/Klasifikacija-to-k/blob/lilocbench-filtered-map/results/semantic-map-v2/localization-poses.csv.gz) vsebuje ocenjene poti, GT in neodvisno preračunane napake.

C integracija in nova rekonstrukcija dokazov imata 0 različnih celic; ohranjeni so vsi ID-ji. Napake in uspeh so neodvisno preverjeni za 93490 vrstic. Dokazi: build-validation.json, figure-validation.json, localization-validation.json. Neodvisni vizualni Assay ni na voljo in ni štet kot uspešen. V1 zemljevidi in obstoječi video ostanejo ohranjeni.

## Kaj ta različica še ne ocenjuje

V2 ne izračuna kalibrirane verjetnosti, da se posamezna točka premakne. Semantični fixed/movable/uncertain ostanejo nespremenjeni, geometrijski filter pa vodi ločene dokaze in razloge. Lokalizacija uporablja isti matcher brez novih semantičnih uteži. Povečave s fotografijami: [examples-comparison.png](examples-comparison.png), številke: [examples-comparison.csv](examples-comparison.csv). Ločena števila semantičnih zadetkov in celic: [class-counts.csv](class-counts.csv); geometrijska statistika: [map-counts.csv](map-counts.csv).

Deljeni repozitorij vsebuje samo izbrane slike, tabele, dokumentacijo in celične podatke. Celotne poti in numerični izvoz posameznih zadetkov ostanejo v zasebnem repozitoriju.
