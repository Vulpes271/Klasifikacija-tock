# Ponovljivi poskusi LILocBench

Samostojen posnetek veje `lilocbench-filtered-map`, commit **f338c8676d3caae8982ba67c8776124e16b8f9dd**. Nova zgodovina `main` ne vsebuje starega repozitorija. Glavno [poročilo 26. 11. 2026](results/26.11.26/README.md), [Gemmin popravek s prednostjo sprednje kamere](results/26.11.26/05_front_primary_gemma/README.md) in starejša poročila so ohranjeni kot Markdown, numerični rezultati in slike. PDF-ji, predstavitve, uteži, HTTP/pip predpomnilniki in vmesne inferenčne maske niso vključeni.

Uspeh vedno zahteva **položaj <10 cm IN absolutni zaviti yaw <4°**. Manjkajoča ocena šteje kot neuspeh. Glavni preizkus predvaja vseh **8.982** skenov `static_0` po vrsti, brez znane začetne poze ali resetov. Imenovalec je zamrznjenih **6.748** referenčnih poz; med njimi je **3.722** poz hodnika. Referenca se uporablja za vrednotenje; mapirna referenca `lt_changes_0` tudi za gradnjo zemljevida. Starejši AMCL ima drugačno, iz GT podano inicializacijo in zato drugačen protokol.

## 1. Kloniranje in zahteve

```bash
git clone --branch main --single-branch https://github.com/Vulpes271/Klasifikacija-tock.git
cd Klasifikacija-tock
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLCONFIGDIR=/tmp/mpl-lilocbench
```

Preverjeni laboratorijski gostitelj: **Linux x86_64, Ubuntu 26.04 LTS, kernel 7.0.0-43, NVIDIA 610.57.04, RTX 5090 (32 GB), 24 CPU niti, 61 GiB RAM, Docker 29.1.3, Compose 2.40.3**. Vsebnik za modele uporablja CUDA **12.8**, PyTorch **2.7.1+cu128**, Transformers **4.46.0**. Gostiteljski CUDA toolkit ni potreben. Potrebujete NVIDIA Container Toolkit in delujoč `docker run --gpus all`; preverjanje shranjenih tabel GPU-ja ne potrebuje. To je preverjena konfiguracija, ne trditev o najmanjšem gonilniku ali delovanju na vseh GPU-jih. Za celotne 27B modele je priporočena preverjena 32-GB kartica; modeli se uporabljajo zaporedno.

Za Git potrebujete približno 0,5 GB razpakiranih datotek. Za vse slike, modele in razpakirane podatke rezervirajte vsaj **200 GB** diska; celotne javne sekvenčne ZIP datoteke vsebujejo tudi podatke, ki jih ne potrebujemo. Prenosnik v kodi uporablja HTTP Range in pridobi zahtevane člane, ne celotnih arhivov. Celotna inferenca traja več ur; pri spodnjem preverjanju ni ponovljena.

## 2. Gradnja vseh okolij

Vrstni red je pomemben: SAM izhaja iz pravkar zgrajene Florence slike. Nobena slika `:local` ni potrebna.

```bash
docker build -f docker/Dockerfile.cpu -t lilocbench-cpu:20261126 .
docker build -f docker/thud-florence.Dockerfile -t lilocbench-florence:20261126 .
docker build -f docker/Dockerfile.sam2 -t lilocbench-sam2:20261126 .
docker build -f docker/Dockerfile.amcl -t lilocbench-amcl:1.3.12 .
docker compose -f compose.yaml -f compose.gpu.yaml config --quiet
```

Osnovne slike so pripete na javne SHA-256 digeste. SAM je pripet na source commit `2b90b9f5ceec907a1c18123530e92e794ad901a4`. AMCL in map server sta zgrajena iz Nav2 **1.3.12**, commit `6be3614013ec586051b86c97b919b293281490fe`; starih Debian paketov te različice ni več na živem apt strežniku. ROS Jazzy in prevajalnik sta vključena. Python odvisnosti za geometrijo in vrednotenje so določene v [requirements-localization.txt](requirements-localization.txt); Docker gradi z zamrznjenimi prehodnimi odvisnostmi iz `requirements-{cpu,vision,sam-extra}.lock`. Python 3.14.4, NumPy 2.3.5 in SciPy 1.16.3 so v CPU sliki, skladno z izvirnim CPU okoljem poročila; GPU slika ohrani svoj Python 3.11/NumPy 1.26.4; na gostitelju za te ukaze zadostuje Python 3 za pomožne skripte.

## 3. Hitro preverjanje shranjenih podatkov — brez modelov ali mreže

```bash
docker run --rm --network none -v "$PWD:$PWD" -w "$PWD" lilocbench-cpu:20261126 sh repro/test.sh
docker run --rm --network none -v "$PWD:$PWD" -w "$PWD" lilocbench-cpu:20261126 python repro/verify.py
docker run --rm --network none -v "$PWD:$PWD" -w "$PWD" lilocbench-cpu:20261126 python repro/verify_older.py
docker run --rm --network none -v "$PWD:$PWD" -w "$PWD" lilocbench-cpu:20261126 python repro/smoke.py
docker run --rm --network none -v "$PWD:$PWD" -w "$PWD" lilocbench-florence:20261126 python repro/plot.py
```

Izris uporablja pripeto Florence okolje s Python 3.11 in Matplotlib 3.9.2, brez GPU-ja ali nalaganja uteži; lokalizacija in metrični auditi uporabljajo izvirne CPU različice.

Prvi ukaz preveri teste in materializira kontrolno preverjene numerične vhode v ignorirano `data/`. Ti ukazi ne kličejo modelov. `verify.py` ne zaupa shranjeni zastavici `success`: iz koordinat in neodvisnega GT ponovno izračuna n/N, manjkajoče ocene, RMSE in P95 za **44 + 4** konfiguracije. Preveri tudi vrstni red/čase vseh skenov, masko in 22 vrstic parne primerjave. `verify_older.py` preveri starejše lokalizacijske tabele, vključno z **80** zagoni filtriranega mappinga (4 sekvence × 2 zemljevida × 10 semen, populacijski SD).

Pričakovani glavni rezultati:

| Gemma, adaptive_lidar | Uspeh | Delež |
|---|---:|---:|
| front | 5405/6748 | 80,10 % |
| three | 4960/6748 | 73,50 % |
| corrected | 3941/6748 | 58,40 % |
| corrected_tracking | 5332/6748 | 79,02 % |

Izhodi preverjanja: `verification/{validation.json,recomputed.csv,older-validation.json}`. Kratek dejanski izračun 120 skenov: `verification/smoke/gemma/runs/three-adaptive_objects_bonus-front_1hz/`. Obnovljeni grafi: `verification/figures/{qwen,gemma,front-primary}/`; izvirne objavljene slike ostanejo v `results/26.11.26/`. Lestvica položajne napake je 0 cm zeleno → 30 cm rdeče, črtkano so izločeni odseki. Preverjanje kontrolnih vsot vključuje tudi dodatne objavljene auditne tabele; preverjanje njihove celotne geometrijske/inferenčne izpeljave zahteva spodnji surovi zagon.

## 4. Modeli iz javnih virov in GPU-preizkus

```bash
python3 repro/models.py
docker compose -f compose.yaml -f compose.gpu.yaml up -d --wait ollama
python3 repro/models.py --ollama
python3 repro/check_sources.py
# Dve kratki besedilni klasifikaciji, brez ponovitve benchmarka:
python3 repro/llm_smoke.py
docker run --rm --network none --gpus all -e HOME=/tmp -v "$PWD:$PWD" -w "$PWD" lilocbench-sam2:20261126 python repro/vision_smoke.py
```

Compose uporablja lastno novo prostornino `lilocbench_ollama-models` in vsebnik `lilocbench-ollama-1`; na gostitelju ne objavlja vrat. `models.py --ollama` prenese oba taga in preveri celotna manifesta. Vsebnika Gemma in Florence ne potrebujeta slikovnega vhoda v LLM: Qwen/Gemma razvrščata zamrznjena **besedila** Florence. Surove maske izdela SAM.

| Model | Zamrznjena različica |
|---|---|
| [Florence-2-large](https://huggingface.co/microsoft/Florence-2-large/tree/21a599d414c4d928c9032694c424fb94458e3594) | `21a599d414c4d928c9032694c424fb94458e3594`, FP16, eager, 2048 tokenov, 3 beams |
| [SAM 2.1 Hiera Small](https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_small.pt) | checkpoint SHA-256 `6d1aa6f30de5c92224f8172114de081d104bbd23dd9dc5c58996f0cad5dc4d38` |
| [Qwen](https://ollama.com/library/qwen3.5:27b-q4_K_M) | `qwen3.5:27b-q4_K_M`, manifest `64ae5b1d651fb2709d5928ccb8dcfb4bb2cc9c2c8001ac34497e36a6cf905b59` |
| [Gemma](https://ollama.com/library/gemma3:27b-it-q4_K_M) | `gemma3:27b-it-q4_K_M`, manifest `6be2e2ba6843b9255820e2de2cbbe75cfdef0294ac7a531572e654d6e0eefe7d` |

Ollama slika je pripeta na digest, laboratorijsko preverjena različica je **0.40.4**. [Modelne kontrolne vsote](repro/models.sha256.json) preverijo tudi Florence remote-code in tokenizer datoteke. Sprememba javnega taga ali datoteke povzroči napako, ne tihe zamenjave. Pozivi in vzorčenje: [configs/pipeline.json](configs/pipeline.json), `configs/prompts/` (seed 42, T=0,3, context 8192, output 2048, top_p 0,8, top_k 20, presence_penalty 1,5). Izmerjene zakasnitve v shranjenih rezultatih so zamrznjen vhod; pri novi inferenci in drugi strojni opremi bodo drugačne.

## 5. Prenos LILocBench in pričakovane poti

Dejanski javni vir je [LILocBench, Univerza v Bonnu](https://www.ipb.uni-bonn.de/html/projects/localization_benchmark/). Za vsako od **mapping, static_0, dynamics_0, lt_changes_0, lt_changes_dynamics_0**:

- ZIP: `https://www.ipb.uni-bonn.de/html/projects/localization_benchmark/data/data_files_zipped/<sekvenca>.zip`
- GT: `https://www.ipb.uni-bonn.de/html/projects/localization_benchmark/data/gt_poses_public/<sekvenca>/gt_poses.txt`
- Uradni zemljevid: `https://www.ipb.uni-bonn.de/html/projects/localization_benchmark/data/map_office.zip`.

```bash
docker run --rm -v "$PWD:$PWD" -w "$PWD" lilocbench-cpu:20261126 python repro/prepare_data.py
```

Rezultat: `data/lilocbench-pilot/<sekvenca>/{gt_poses.txt,transformations.yaml,laser_scan_front/{ranges.txt,laser_specs.yaml},dingo_velocity_controller/odom.txt,camera_front/color/intrinsics.yaml}`. Dodatni koraki za RGB prenesejo `camera_{front,left,right}/color/{intrinsics.yaml,images/<timestamp>.png}` in arhivski indeks. Zahtevane kalibracije, vključno s stranskima kamerama za `lt_changes_0` in `static_0`, so vključene v `repro/calibration/`; koordinatni pretvorbi sta `base_link → scan_front_link` in `base_link → camera_*_color_optical_frame`. Surovi pripravljeni skeni: `data/lilocbench-filtered-map/<sekvenca>/raw.{npz,json}`. Kontrolne vsote javnih osnovnih datotek so v [public-data.sha256.json](repro/public-data.sha256.json); RGB vsebina se beleži s SHA-256 pri inferenci. GT se interpolira brez ekstrapolacije in brez vrzeli nad 150 ms. Preverjeno število skenov: mapping **12.180**, static_0 **8.982**, dynamics_0 **2.400**, lt_changes_0 **6.540**, lt_changes_dynamics_0 **8.385**.

V Git so vključeni **zamrznjeni numerični preizkusni vhodi** `repro/fixtures/` in referenčne tabele `repro/reference/`, ne HTTP/ZIP/pip predpomnilnik. Zato hitro preverjanje deluje takoj po klonu. Priprava iz surovih datotek ponovno zgradi numerične matrike. [Uradni evaluator](https://github.com/PRBonn/LILocBench) je vključen iz commita `68e86f33ae3ff660444b92093fb98ca4d5633b46`, s pripadajočim virom in checksumom. Noben ukaz ne potrebuje dostopa do starega Git repozitorija ali laboratorijske domače mape.

## 6. Posamezna konfiguracija ali celotna primerjava na shranjenih zemljevidih

Vsaka vrstica glavnih tabel ima točen ukaz, protokol in pričakovani n/N v [repro/experiments.csv](repro/experiments.csv). Primer:

```bash
docker run --rm --network none -v "$PWD:$PWD" -w "$PWD" lilocbench-cpu:20261126 python repro/replay.py --classifier gemma --map front --method adaptive_lidar --camera front_1hz
docker run --rm --network none -v "$PWD:$PWD" -w "$PWD" lilocbench-cpu:20261126 python repro/replay_primary.py --variant corrected_tracking
# vseh 44 osnovnih konfiguracij in 4 različice s prednostjo sprednje kamere:
docker run --rm --network none -v "$PWD:$PWD" -w "$PWD" lilocbench-cpu:20261126 python repro/replay.py --all
docker run --rm --network none -v "$PWD:$PWD" -w "$PWD" lilocbench-cpu:20261126 python repro/replay_primary.py --all
```

Za kratko ponovitev dodajte `--limit 120`. Izhodi so ločeni v `reproduction/{replay,front-primary}/`, pod `*/runs/<konfiguracija>/{poses.csv,complete.json}` oziroma `smoke.{csv,json}`. `complete.json` prepreči nenamerno ponovitev zaključenega izračuna; za novo neodvisno ponovitev uporabite `--output reproduction/druga-ponovitev`. Objavljeni rezultati se ne prepisujejo.

Pet zemljevidov: **original** (nefiltriran `lt_changes_0`), **front** (filter sprednje kamere), **three** (tri kamere), **tracked** (časovno/objektno potrjevanje in SAM sledenje), **empty** (neodvisni `mapping`, ni certificirano prazna soba). Štirje postopki so `baseline`, `adaptive_lidar`, `adaptive_objects`, `adaptive_objects_bonus`. Na vsaki mreži so vsi štirje pri `front_1hz`, dodatno je bonus na `three` pri `three_1hz` in ciljnem `three_5hz`: **22 konfiguracij na klasifikator**. Baseline/adaptive_lidar med lokalizacijo slik ne uporabljata. Ciljni 5 Hz ni doseženih 5 Hz: en delavec obdela kamere zaporedno, zasedene termine preskoči; veljata izmerjena `available_at` in največja starost 1,5 s.

`corrected` ohrani prednost sprednje kamere in njen fixed veto; stranske odstranitve zahtevajo dve resnični neodvisni opažanji z razmikom vsaj 0,3 m in 0,5 s. `corrected_tracking` doda vzročno sledenje; propagacija ni nov glas. Registrirani RGB-D vhod ni na voljo: protokol izrecno uporablja to potrjevalno nadomestilo. [Zamrznjena pravila](results/26.11.26/05_front_primary_gemma/protocol.json).

## 7. Celotna ponovitev iz surovih podatkov

Najprej izvedite gradnjo in pripravo modelov iz razdelkov 2 in 4. Nato:

```bash
# Izpiše točen vrstni red in vse ukaze, brez izvajanja:
python3 repro/raw.py
# Večurni zagon v NOVI mapi reproduction/raw:
python3 repro/raw.py --run
# Nadaljevanje ene faze po pregledu napake; preskočite že uspešne faze:
python3 repro/raw.py --run --resume --only gemma26
```

Orkestrator uporablja Python standardno knjižnico na gostitelju in priložena vsebniška okolja. V novo mapo kopira kodo in zamrznjeno zasnovo; uteži so povezane s hardlinki po preverjenem prenosu. Prejšnjih inferenčnih/masknih/HTTP predpomnilnikov ne kopira. Vsi rezultati, protokoli, nove inference, metrike in grafi so znotraj `reproduction/raw/{data,results,docs}`. Vsebinska ponovitev iz surovih slik ni zagotovilo bitno enakih generacij ali časov; pričakovane **objavljene številke** preverja zgornji offline audit.

Vrstni red odvisnosti in povezava starejših tabel:

| Poročilo/tabele | Konfiguracija | Izvajalnik oziroma faza `repro/raw.py` |
|---|---|---|
| pilot, A/B/C, prostorske regije | `lilocbench-pilot.json`, `lilocbench-abc.json` | `full`, `abc`; `python -m llm_object_classifier.localization_pilot` za prvotni 30-s pilot |
| celotni A/B/C | `lilocbench-full.json` | `full` |
| Qwen/Gemma, 51 s | `lilocbench-qwen-gemma.json` | `classifiers` |
| RGB 1/5 Hz, isti odsek | `lilocbench-rgb-rate.json` | `rates` |
| mapping, 4 sekvence × semena 42–51 | `lilocbench-filtered-map.json` | `mapping` |
| obratni AMCL, tri kamere | `lilocbench-reverse.json` | `reverse` |
| kratek obratni test, neodvisni in sekvenčni | `docs/lilocbench-reverse-short/protocol.json` | `short` |
| scan-to-map | `lilocbench-scan-to-map.json` | `scan` |
| sledenje/potrjevanje/ablacije | `lilocbench-{tracking,relocalization,temporal-cells,ablations}.json` | `tracking`, `confirmed`, `temporal`, `ablations` |
| objektni/časovni zemljevid in sveža sprednja kamera | `results/21.11.26/protocol.json`, `results/25.11.26/protocol.json` | `pilot`, `objects`, `front_query`, `adaptive` |
| poročilo 26. 11., Qwen in Gemma | `results/26.11.26/protocol.json` | `design26`, `query26`, `qwen26`, `gemma26` |
| prednost sprednje kamere, sledenje | `results/26.11.26/05_front_primary_gemma/protocol.json` | `front_primary` |

Starejši odsek Qwen/Gemma mora dati 567/765 brez filtra, 491/765 Qwen in 493/765 Gemma; gostejši RGB 519/765. Celotni `lt_changes_0` A/B/C poroča B 4480/6534 in C 4488/6534. Tabele devetih metrik filtriranega mappinga in populacijski SD so v `docs/lilocbench-filtered-map/metrics.json`, ostale številke pa v vsakem povezanem poročilu. Metrične tabele in grafi se zapišejo v `results/lilocbench-*` ter `docs/lilocbench-*`; datirani poskusi uporabljajo `results/{21.11.26,25.11.26,26.11.26}` znotraj nove delovne mape.

Manjkajoča lokalna `pilot.py`, `gpu.py`, njun `protocol.json` in prenosnik `fetch_rgb.py` so vključeni pri `results/21.11.26/`; [provenienca](repro/local-dependencies.json) loči dodatke iz lokalnega delovnega drevesa od commita f338c86. Prvotni Qwenov objavljeni CSV je vključen neposredno in preverjen s SHA-256; `git show` ali `merge-base` na starih commitih nista potrebna. Stare absolutne poti v arhivskih auditnih zapisih so provenienca, ne izvajalni vhod.

## 8. Kaj je bilo dejansko preverjeno

Glejte [VALIDATION.md](VALIDATION.md) in `repro/validation/` za preizkus iz svežega lokalnega klona, gradnje, teste, preračunane tabele in kratke preizkuse. Dolge inference, vseh 48 polnih lokalizacijskih ponovitev in celotni surovi orkestrator ob pripravi tega paketa **niso bili ponovno izvedeni**. Pri pregledu so uporabljeni obstoječi rezultati, kot zahtevano. Ločeno od offline preverjanja sta oba 27B modela na novo prenesena v novo Ollama prostornino in preverjena s polnima digestoma. Preverjen je tudi javni prenos in priprava vseh petih surovih sekvenc.

Podatki in izpeljani zemljevidi/slike: **Trekel et al., LILocBench, IROS 2025, CC BY-NC-SA 4.0**. Upoštevajte [licenco podatkov](https://creativecommons.org/licenses/by-nc-sa/4.0/). Florence in SAM ohranjata svoji izvorni licenci; to besedilo ne spreminja licenc modelov ali kode.
