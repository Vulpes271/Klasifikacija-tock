# Prostorski seznam predmetov in prilagodljivo uteževanje — 25. 11. 2026

Končana primerjava **petih mrež × treh lokalizatorjev**. Testni vhod je v vseh primerih originalni `static_0`, ista kolesna odometrija in uradna kalibracija. Uspeh pomeni **položaj <10 cm IN zasuk <4°**. GT ni vhod nobenega novega lokalizatorja, razvrščanja zanesljivosti ali opazovanja predmetov; uporablja se samo v naknadni evalvaciji. Pri gradnji zemljevida so dovoljene mapirne poze `lt_changes_0`. [Zamrznjeni protokol](protocol.json).

## Zemljevid in objects.json

Tri-kamerni zemljevid je **dejansko ponovno zgrajen iz vseh 6540 skenov lt_changes_0** z obstoječim filtrom/integratorjem; celico za celico je enak prejšnji mreži. Ostale obstoječe mreže so ponovno uporabljene. `original`: brez filtra; `front`: ena kamera; `three`: tri kamere; `tracked`: zadnji zemljevid s sledenjem iz 21. 11.; `empty`: neodvisni kontrolni mapping (ni zagotovljeno prazen prostor).

Ob vsaki native LiDAR mreži je isti [objects.json](objects.json), tudi prek `maps/<ime>/objects.json`. Iz 69587 opažanj vseh treh mapirnih kamer iz pilota 04 nastane 3302 hipotez, 477 zanesljivo umeščenih fixed hipotez in 57 konfliktov. Razred, ID, lega/površinsko območje, fixed/movable/uncertain, zanesljivost in število opažanj so izrecni. Kanonična vrsta in bližina ≤0,6 m od fiksnega sidra združita ponovitve; konflikt ostane uncertain, brez podpore je lega null. Imena fixed razredov so dodatno poenotena (npr. white door/doors → door). Za zanesljivo lego so potrebni ≥3 časi čez ≥0,5 s in omejen raztros. ID ni ročno potrjena fizična identiteta; veliki predmeti se lahko razcepijo na površinske hipoteze. Isti seznam pri vseh mrežah izolira učinek geometrije; kontrola ne dobi seznama iz query GT ali nove semantične prednosti.

![Primarna ponovno zgrajena mreža s predmeti in ID-ji](primary-map-objects.png)

![Vse mreže in predmeti](maps-objects.png)

## Metode in realna omejitev opazovanj

- **baseline:** nespremenjeni sekvenčni matcher s potrjevanjem oddaljenih predlogov in odometrijo; pet shranjenih celotnih voženj je ponovno uporabljenih po preverbi kode, parametrov, skenov in mreže.
- **adaptive_lidar:** ista geometrijska mreža in isti lokalni/globalni matcher, dodatno SE(2) uteževanje korekcije proti odometrijski napovedi. Šibek/dvoumen fit: LiDAR 0,1, odometrija 0,9; zavrnjen LiDAR: samo odometrija. Pet zaporednih močnih podpor (≥0,20 s) obnovi utež LiDAR 0,8. Močna podpora zahteva score ≥0,35, margin ≥0,03, ≥50 % ujemanj in ≥70 % znanih zadetkov. Poza je do potrditve negotova. To je eksplicitno linearno mešanje translacije z ovitim kotnim residualom (predikcija + utež × korekcija), ne učenje kovarianc ali popoln probabilistični filter. Prvi potrjeni globalni predlog vzpostavi koordinatni okvir brez začetne poze; do nove potrditve je lahko negotov.
- **adaptive_objects:** enako uteževanje, močna podpora pa potrebuje še **več prostorsko skladnih fixed predmetov** iz naloženega seznama. ≥2 različna ID-ja, razdalja opaženih predmetov ≥0,75 m, residual ≤0,50 m in mediana ≤0,35 m, prednost prve asociacije pred drugo ≥0,10 m. En predmet, podvojena maska, nasprotujoč razred, odsotna/zastarela opazovanja ne potrdijo znanega območja. Pet zaporednih skupnih podpor znova okrepi LiDAR. Algoritemska oznaka znanega območja ni referenčna maska pokritosti.

Za query so **ponovno uporabljeni celotni shranjeni native Florence OD odgovori** na približno 1 Hz sprednjih slikah. Nova SAM segmentacija je izračunana le za door/window/radiator/cabinet. Ni novih Florence ali Qwen inferenc. Izvirne maske in ≥3 kalibrirani sklenjeni LiDAR zadetki dajo lokalno površinsko lego; najbližja skupina in preverjanje razpona zmanjšata ozadje, ne zagotavljata semantične pravilnosti. 599 slik daje 302 opazovanj, 221 slik ima opažanja in 64 več opažanj. LiDAR rangov ne filtriramo in ne prenašamo maske na novo sliko. Predmeti so med časi pomaknjeni z relativno odometrijo. Razpoložljivost vključuje shranjeni čas Florence, novi SAM/obdelavo, projekcijo in konec izvornega skena; opazovanja pred začetkom globalne epizode ali starejša od 1,5 s so izključena. [Evidenca](fixed-observations.json), [revizija](evidence-audit.json).

## Lokalizacija med vožnjo

Vse metode neprekinjeno predvajajo 8982 skenov, brez resetov ob vstopu v sobo ali masko. Glavna maska je točno obstoječi presek: **7550 pokritih GT poz**, od teh **478 v sobi**; **1426 GT poz zunaj** je poročanih ločeno, 6 skenov nima GT. Maska ne vodi uteževanja. Manjkajoča ocena je neuspeh; RMSE/P95 sta nad razpoložljivimi ocenami.

| Mreža | Metoda | Uspeh pokrito | Uspeh soba | Položaj RMSE / P95 [cm] | Zasuk RMSE / P95 [°] | Manjkajoče pokrito | Dodatni drift zunaj, med/P95 [m] |
|---|---|---:|---:|---:|---:|---:|---:|
| original | baseline | 4768/7550 | 134/478 | 310.52 / 558.62 | 20.77 / 82.95 | 3 | 0.022 / 4.489 |
| original | adaptive_lidar | 4162/7550 | 80/478 | 171.23 / 385.82 | 4.53 / 10.32 | 3 | 0.014 / 1.929 |
| original | adaptive_objects | 1447/7550 | 0/478 | 232.27 / 401.63 | 13.12 / 28.53 | 3 | 0.004 / 1.992 |
| front | baseline | 5033/7550 | 140/478 | 229.69 / 97.23 | 23.02 / 8.98 | 3 | 0.012 / 6.128 |
| front | adaptive_lidar | 5074/7550 | 192/478 | 59.18 / 149.77 | 2.37 / 5.05 | 3 | 0.007 / 0.248 |
| front | adaptive_objects | 3466/7550 | 0/478 | 209.40 / 443.41 | 8.24 / 15.27 | 3 | 0.004 / 1.249 |
| three | baseline | 5400/7550 | 134/478 | 118.45 / 309.84 | 18.54 / 8.27 | 3 | 0.017 / 2.708 |
| three | adaptive_lidar | 3496/7550 | 40/478 | 130.32 / 218.74 | 7.39 / 22.92 | 3 | 0.006 / 1.282 |
| three | adaptive_objects | 3433/7550 | 72/478 | 153.92 / 315.84 | 10.72 / 23.80 | 3 | 0.004 / 0.258 |
| tracked | baseline | 5005/7550 | 141/478 | 305.37 / 770.40 | 28.38 / 86.26 | 49 | 0.028 / 4.848 |
| tracked | adaptive_lidar | 3019/7550 | 0/478 | 194.17 / 432.42 | 11.40 / 23.22 | 49 | 0.004 / 1.281 |
| tracked | adaptive_objects | 3059/7550 | 0/478 | 175.12 / 358.47 | 12.69 / 23.56 | 49 | 0.004 / 1.300 |
| empty | baseline | 5970/7550 | 115/478 | 306.83 / 46.29 | 29.52 / 4.75 | 3 | 0.019 / 0.144 |
| empty | adaptive_lidar | 5911/7550 | 39/478 | 48.41 / 39.94 | 3.37 / 4.28 | 3 | 0.010 / 0.078 |
| empty | adaptive_objects | 5993/7550 | 62/478 | 48.38 / 40.77 | 3.40 / 4.30 | 3 | 0.005 / 0.081 |

[Celotna tabela](driving-summary.csv) vključuje tudi confident_success, negotove ocene, sekundarne sobne/zunanje RMSE/P95 in uteži. Geometrijski uspeh ne zahteva confident zastavice, skladno z dosedanjim protokolom; zato oba podatka nista zamenljiva. CSV dodatno loči `confident_wrong` (zanesljivo označena, a geometrijsko napačna ocena) in `uncertain_success` (pravilna, a negotova ocena), da zanesljivosti ne enačimo s pravilnostjo.

### Zunaj skupne pokritosti

Zgornji drift je razlika **relativnega premika ocenjene poti in relativnega GT premika od vstopnega sidra do konca iste neprekinjene zunanje epizode**, brez prištevanja začetne globalne napake. Ni reset algoritma in ne uporablja GT kot vhod odometrije. Posebej je podan čisti wheel-only drift na istih epizodah: mediana/P95 endpointa **0.003/0.118 m**. Slednji je skupen vsem metodam. [Drift po epizodah](outside-drift.csv) · [čisti wheel-only drift](wheel-only-outside-drift.csv). Absolutna lokalizacijska napaka zunaj je ločena v driving-summary; ni poimenovana čisti odometrijski drift.

## Globalna lokalizacija brez začetne poze

[Istih 10 naključnih začetkov](global-starts.json), seme 42, vzorčeno brez ponavljanja iz časovnih indeksov, ne iz GT ali pokritosti. Vsak nov zagon ima `pose=None`, isti široki iskalni prior in samo relativno kolesno odometrijo; začetne poze lokalizator ne prejme. Za vse 15 konfiguracij so ista **30 s** okna. Nekatera se časovno prekrivajo, zato niso neodvisni statistični vzorci. Stabilna pravilna poza pomeni **≥1 s neprekinjenega geometrijskega uspeha** z veljavnim GT. Primarni čas je čas posnetka od začetnega skena do konca potrditve te stabilnosti; začetek stabilnega intervala je v CSV. To ni stenski čas CPU. CSV posebej vsebuje vsoto izmerjenih obdelav do stabilnosti in njeno mediano/P95, časi celotnih konfiguracij pa so v runtime.csv. Neuspešni zagoni so desno cenzurirani ob 30 s, ne pretvorjeni v uspeh ali vstavljeni v percentile. Mediana/P95 velja samo za uspešne zagone. Globalna evalvacija uporablja vse veljavne GT poze okna, ne le pokritih; pokritost začetka je zapisana naknadno. Confident stabilnost je ločena sekundarna kolona.

| Mreža | Metoda | Uspešni zagoni | Čas mediana / P95 [s] | Cenzurirani | Confident uspešni |
|---|---|---:|---:|---:|---:|
| original | baseline | 10/10 | 12.07 / 20.29 | 0 | 10 |
| original | adaptive_lidar | 8/10 | 8.93 / 22.07 | 2 | 5 |
| original | adaptive_objects | 8/10 | 8.93 / 21.88 | 2 | 0 |
| front | baseline | 10/10 | 11.93 / 19.54 | 0 | 10 |
| front | adaptive_lidar | 8/10 | 8.93 / 21.11 | 2 | 5 |
| front | adaptive_objects | 8/10 | 8.93 / 20.97 | 2 | 0 |
| three | baseline | 10/10 | 11.97 / 19.08 | 0 | 10 |
| three | adaptive_lidar | 10/10 | 11.97 / 23.78 | 0 | 7 |
| three | adaptive_objects | 9/10 | 10.47 / 23.47 | 1 | 0 |
| tracked | baseline | 10/10 | 9.37 / 19.96 | 0 | 10 |
| tracked | adaptive_lidar | 9/10 | 8.47 / 21.39 | 1 | 7 |
| tracked | adaptive_objects | 8/10 | 5.83 / 15.97 | 2 | 0 |
| empty | baseline | 9/10 | 1.33 / 14.04 | 1 | 9 |
| empty | adaptive_lidar | 8/10 | 1.33 / 2.57 | 2 | 8 |
| empty | adaptive_objects | 8/10 | 1.30 / 1.51 | 2 | 0 |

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

## Opazljivost stalnih predmetov in rezultat dodatnega seznama

| Mreža | Skeni z močno podporo predmetov | Najdaljše skupno močno zaporedje | Skeni z obnovljeno visoko utežjo LiDAR |
|---|---:|---:|---:|
| original | 163 | 40 | 49 |
| front | 352 | 29 | 62 |
| three | 398 | 15 | 40 |
| tracked | 269 | 16 | 49 |
| empty | 682 | 39 | 260 |

Visoka utež zahteva pet zaporednih skupnih podpor. Če naravna opažanja tega ne dosežejo, je pravilnost prehoda potrjena samo s funkcijskim testom; vožnja ostane pretežno odometrijska in negotova. To omeji sklep o uporabnosti samega seznama: primerjamo konkreten zamrznjeni detektor, vidnost in pragove, ne idealne semantične lokalizacije. Pragovi po tem vpogledu niso bili spremenjeni.

- **original**: dodatek seznama spremeni geometrijski uspeh 4162/7550 → 1447/7550 (-35.96 odstotne točke). To je en preizkus; frekvenca in omejena vidnost stalnih predmetov sta bistveni za razlago.
- **front**: dodatek seznama spremeni geometrijski uspeh 5074/7550 → 3466/7550 (-21.30 odstotne točke). To je en preizkus; frekvenca in omejena vidnost stalnih predmetov sta bistveni za razlago.
- **three**: dodatek seznama spremeni geometrijski uspeh 3496/7550 → 3433/7550 (-0.83 odstotne točke). To je en preizkus; frekvenca in omejena vidnost stalnih predmetov sta bistveni za razlago.
- **tracked**: dodatek seznama spremeni geometrijski uspeh 3019/7550 → 3059/7550 (+0.53 odstotne točke). To je en preizkus; frekvenca in omejena vidnost stalnih predmetov sta bistveni za razlago.
- **empty**: dodatek seznama spremeni geometrijski uspeh 5911/7550 → 5993/7550 (+1.09 odstotne točke). To je en preizkus; frekvenca in omejena vidnost stalnih predmetov sta bistveni za razlago.
