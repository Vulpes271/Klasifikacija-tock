# Qwen–Gemma: bonusno uteževanje in dejansko obiskani prostori

[Prva faza — Qwen](qwen/README.md) · [Druga faza — Gemma](gemma/README.md) · [Skupni protokol](protocol.json) · [CSV primerjave](qwen-gemma.csv)

Ista sekvenca `static_0`, vseh 8.982 skenov po vrsti brez resetov, iste nastavitve in odometrija. Imenovalec je **6.748** referenčnih poz na skupno znanih delih hodnika in sob, v katere je robot med mapiranjem tudi zapeljal. Uspeh zahteva napako **<10 cm in <4° hkrati**; manjkajoče ocene štejejo kot neuspeh. [Razlaga in izris maske](evaluation-mask.png).

Po prvi objavi je Gemma 3 27B Q4_K_M zamenjala samo klasifikacijo fixed/movable/uncertain na istih zamrznjenih Florence besedilih, pozivih in možnostih vzorčenja. SAM maske so skupne; prostorski seznami, osnovni filtri, časovni glasovi in sledenje so zgrajeni na novo iz Gemminih oznak. Nefiltrirana in kontrolna geometrija sta po definiciji neodvisni od klasifikacije. Isti sveži zapisi kamer in izmerjene zakasnitve veljajo v obeh fazah. Neveljavni odgovori niso popravljeni ali ponovno vzorčeni. [Gemmin pregled klasifikacije](gemma/classification-audit.json).

Na trikamerni mreži z bonusom in sprednjo kamero pri 1 Hz se uspeh spremeni 4197/6748 (62.20 %) → 5090/6748 (75.43 %). P95 položaja se hkrati poslabša 217.48 → 646.18 cm, P95 zasuka 22.67 → 32.71°. Višji delež uspešnih poz zato ne pomeni manj velikih odklonov; rezultat je odvisen od mreže, metode in kamer.

Qwenova osnova je nespremenjeni povzetek in celotni CSV poz iz prve objave. Pozno končani stari delavec je prepisal en lokalni vmesni rezultat; ta je izločen, primerjava pa bere objavljeni podatkovni posnetek. Nobena vožnja ali model zaradi tega nista ponovljena. [Zamrznjena osnova](qwen/frozen-publication.json) · [končno preverjanje](validation.json).

| Mreža | Lokalizator | Kamere | Qwen n/N (%) | Gemma n/N (%) | Razlika [odstotne točke] |
|---|---|---|---:|---:|---:|
| original | baseline | front_1hz | 4496/6748 (66.63) | 4496/6748 (66.63) | +0.00 |
| original | adaptive_lidar | front_1hz | 3970/6748 (58.83) | 3970/6748 (58.83) | +0.00 |
| original | adaptive_objects | front_1hz | 1447/6748 (21.44) | 2271/6748 (33.65) | +12.21 |
| original | adaptive_objects_bonus | front_1hz | 3703/6748 (54.88) | 4678/6748 (69.32) | +14.45 |
| front | baseline | front_1hz | 4694/6748 (69.56) | 5373/6748 (79.62) | +10.06 |
| front | adaptive_lidar | front_1hz | 4760/6748 (70.54) | 5405/6748 (80.10) | +9.56 |
| front | adaptive_objects | front_1hz | 3279/6748 (48.59) | 3735/6748 (55.35) | +6.76 |
| front | adaptive_objects_bonus | front_1hz | 5187/6748 (76.87) | 5108/6748 (75.70) | -1.17 |
| three | baseline | front_1hz | 4984/6748 (73.86) | 4881/6748 (72.33) | -1.53 |
| three | adaptive_lidar | front_1hz | 3216/6748 (47.66) | 4960/6748 (73.50) | +25.84 |
| three | adaptive_objects | front_1hz | 3121/6748 (46.25) | 1353/6748 (20.05) | -26.20 |
| three | adaptive_objects_bonus | front_1hz | 4197/6748 (62.20) | 5090/6748 (75.43) | +13.23 |
| three | adaptive_objects_bonus | three_1hz | 4403/6748 (65.25) | 4487/6748 (66.49) | +1.24 |
| three | adaptive_objects_bonus | three_5hz | 3481/6748 (51.59) | 4845/6748 (71.80) | +20.21 |
| tracked | baseline | front_1hz | 4597/6748 (68.12) | 4116/6748 (61.00) | -7.13 |
| tracked | adaptive_lidar | front_1hz | 2625/6748 (38.90) | 4334/6748 (64.23) | +25.33 |
| tracked | adaptive_objects | front_1hz | 2874/6748 (42.59) | 3889/6748 (57.63) | +15.04 |
| tracked | adaptive_objects_bonus | front_1hz | 4127/6748 (61.16) | 3842/6748 (56.94) | -4.22 |
| empty | baseline | front_1hz | 5308/6748 (78.66) | 5308/6748 (78.66) | +0.00 |
| empty | adaptive_lidar | front_1hz | 5283/6748 (78.29) | 5283/6748 (78.29) | +0.00 |
| empty | adaptive_objects | front_1hz | 5325/6748 (78.91) | 4506/6748 (66.78) | -12.14 |
| empty | adaptive_objects_bonus | front_1hz | 5546/6748 (82.19) | 5283/6748 (78.29) | -3.90 |

## Izrisi

Qwen:
![Qwen](qwen/trajectories.png)

Gemma:
![Gemma](gemma/trajectories.png)

Vsi izrisi uporabljajo enako lestvico položajne napake **0 cm zeleno → 30 cm rdeče**, večje napake so nasičene. Celotne poti vključujejo tudi izločene odseke, prikazane črtkano. Referenčne poze so samo za vrednotenje in izrise; zemljevidi uporabljajo mapirno referenco kot v izhodiščnem postopku.

Primerjava velja za en determinističen prehod vsake nove konfiguracije. Prednost posamezne celice ni trditev o splošni statistični premoči. Časi, n/N, manjkajoče ocene, RMSE in P95 so v obeh faznih poročilih in CSV-jih. Surovi podatki ter predpomnilniki ostanejo lokalno.
