# Qwen: adaptive_objects_bonus

[Skupni zamrznjeni protokol](../protocol.json) · [maska po pozah](../evaluation-mask.csv) · [maska in obe referenčni poti](../evaluation-mask.png).

Celotna vožnja `static_0`: 8.982 skenov, isto zaporedje, kolesna odometrija in neznana začetna poza, brez ponovne inicializacije. Referenca ni vhod lokalizatorja. Primarni imenovalec je **6.748** istih referenčnih poz v skupno znani geometriji ter hodniku/sobah, v katere je robot dejansko zapeljal pri mapiranju `lt_changes_0` in pri testu. Meje prostorov so določene iz tlorisa in referenčnih poti pred izračunom novih uspešnosti. Sobe, opažene samo od zunaj, niso vključene. Maska je konzervativna, ročno opisana s pravokotniki v protokolu; ni trditev o samodejni segmentaciji sob. Iz prejšnjih 7.550 poz je izločenih 802. Ista maska in pragovi veljajo za Qwen in Gemmo. Manjkajoča ocena je neuspeh; RMSE/P95 veljata za razpoložljive ocene.

**Bonus:** močne LiDAR-podpore štejejo v isto zaporedje kot pri adaptive_lidar, tudi med potrjevanjem predloga; samo sprejet popravek sme premakniti pozo. Pet zaporednih močnih ujemanj čez vsaj 0,20 s dvigne utež na 0,8 brez zahteve po predmetih. Pred tem je utež 0,1; samo sprejet močan popravek in prostorsko ujemanje vsaj dveh zanesljivih fixed predmetov jo dvigneta na 0,3. Zavrnjen popravek uporablja samo odometrijo. Ob neznanem začetku prva globalno potrjena LiDAR poza vzpostavi koordinatni sistem; odometrijski izvor se ne obravnava kot znana globalna poza. [Dva regresijska testa](../test_bonus.py).

Stare metode ostanejo nespremenjene. Na vseh petih mrežah so primerjane štiri metode; semantični metodi uporabljata sprednjo kamero pri 1 Hz, baseline in adaptive_lidar pa slik ne uporabljata; dodatno je bonus na trikamerni mreži primerjan s tremi zaporednimi kamerami pri 1 in 5 Hz. Sveže native Florence `<OD>` zaznave, SAM 2.1 in kalibrirane LiDAR-skupine uporabljajo iste štiri vrste kot prej (door/window/radiator/cabinet). Predmeti so prostorske hipoteze površin, združene po razredu in bližini; niso ročno potrjene fizične identitete. Šibka semantika ne preprečuje okrevanja LiDAR-ja.

| Mreža | Lokalizator | Kamere | Uspeh n/N | % | Manjkajoče | RMSE cm / ° | P95 cm / ° |
|---|---|---|---:|---:|---:|---:|---:|
| original | baseline | front_1hz | 4496/6748 | 66.63 | 3 | 250.12 / 19.86 | 481.23 / 12.86 |
| original | adaptive_lidar | front_1hz | 3970/6748 | 58.83 | 3 | 174.76 / 4.67 | 386.13 / 10.55 |
| original | adaptive_objects | front_1hz | 1447/6748 | 21.44 | 3 | 233.46 / 13.29 | 397.59 / 28.61 |
| original | adaptive_objects_bonus | front_1hz | 3703/6748 | 54.88 | 3 | 192.35 / 4.65 | 439.04 / 11.24 |
| front | baseline | front_1hz | 4694/6748 | 69.56 | 3 | 178.03 / 17.51 | 96.02 / 8.02 |
| front | adaptive_lidar | front_1hz | 4760/6748 | 70.54 | 3 | 62.42 / 2.31 | 184.37 / 5.03 |
| front | adaptive_objects | front_1hz | 3279/6748 | 48.59 | 3 | 217.21 / 8.47 | 446.67 / 15.18 |
| front | adaptive_objects_bonus | front_1hz | 5187/6748 | 76.87 | 3 | 48.53 / 3.80 | 55.98 / 7.74 |
| three | baseline | front_1hz | 4984/6748 | 73.86 | 3 | 108.08 / 14.64 | 305.17 / 7.60 |
| three | adaptive_lidar | front_1hz | 3216/6748 | 47.66 | 3 | 132.84 / 7.16 | 218.01 / 22.89 |
| three | adaptive_objects | front_1hz | 3121/6748 | 46.25 | 3 | 158.70 / 10.93 | 315.53 / 23.79 |
| three | adaptive_objects_bonus | front_1hz | 4197/6748 | 62.20 | 3 | 76.96 / 6.78 | 217.48 / 22.67 |
| three | adaptive_objects_bonus | three_1hz | 4403/6748 | 65.25 | 3 | 75.61 / 7.58 | 208.97 / 22.97 |
| three | adaptive_objects_bonus | three_5hz | 3481/6748 | 51.59 | 3 | 198.56 / 9.44 | 511.02 / 22.31 |
| tracked | baseline | front_1hz | 4597/6748 | 68.12 | 49 | 288.40 / 25.13 | 768.83 / 85.10 |
| tracked | adaptive_lidar | front_1hz | 2625/6748 | 38.90 | 49 | 203.37 / 11.71 | 435.02 / 23.20 |
| tracked | adaptive_objects | front_1hz | 2874/6748 | 42.59 | 49 | 161.69 / 12.19 | 337.64 / 22.65 |
| tracked | adaptive_objects_bonus | front_1hz | 4127/6748 | 61.16 | 49 | 146.76 / 21.08 | 410.44 / 52.97 |
| empty | baseline | front_1hz | 5308/6748 | 78.66 | 3 | 324.46 / 31.21 | 46.31 / 4.52 |
| empty | adaptive_lidar | front_1hz | 5283/6748 | 78.29 | 3 | 51.11 / 3.47 | 43.20 / 4.12 |
| empty | adaptive_objects | front_1hz | 5325/6748 | 78.91 | 3 | 51.06 / 3.49 | 43.27 / 4.24 |
| empty | adaptive_objects_bonus | front_1hz | 5546/6748 | 82.19 | 3 | 27.20 / 3.96 | 19.73 / 3.76 |

Uspeh: položaj **<10 cm in zasuk <4° hkrati**. Odstotki vključujejo tudi pravilne, a negotove ocene; ločen confident_success je v CSV. Kontrolna mreža `empty` je neodvisni `mapping`, ne certificirano prazna soba.

## Kamere in dejanske zakasnitve

| Način | Zahtevano Hz | Dejanske skupine Hz | Mediana / P95 do uporabne semantike [s] |
|---|---:|---:|---:|
| front_1hz (ponovna uporaba) | 1 | 1.000 | 0.238 / 0.357 |
| three_1hz | 1 | 1.000 | 0.369 / 0.593 |
| three_5hz | 5 | 2.079 | 0.351 / 0.544 |

RTX 5090; modela naložena in ogreta enkrat. V vsakem načinu je en delavec, tri kamere tečejo zaporedno. Termini med zasedenostjo se preskočijo, skupina postane uporabna po koncu vseh treh kamer in projekcije ter po koncu podpornega skena. Uporablja se samo že razpoložljiva semantika, stara največ 1,5 s; položaj opažanja se prenese s kolesno odometrijo. Maske se ne lepijo na nove slike. Časi novih treh kamer vključujejo dekodiranje, Florence, SAM in projekcijo v pomnilniku, izključujejo HTTP/prenos arhiva ter shranjevanje PNG. Sprednja kamera ohrani prej izmerjene čase, vključno s takratnim projekcijskim I/O; njena stara Florence meritev ne vključuje začetnega odpiranja RGB, nove meritve treh kamer pa dekodiranje vključujejo. Čas semantike ni čas izračuna poze. [Shranjene zaznave in dogodki](../query/) · [čas lokalizatorjev](summary.csv).

![Zemljevidi](maps.png)
![Predmeti](map-objects.png)
![Trajektorije](trajectories.png)

Vsi izrisi imajo lestvico **0 cm zeleno → 30 cm rdeče**, večje napake so nasičeno rdeče. Odseki s polno črto so vključeni v masko, črtkani so izločeni iz imenovalca. Črna je referenca; siva manjkajoča ocena. Posamični izrisi imajo isti obseg osi znotraj primerjave.

[Metrike CSV](summary.csv) · [napake po vseh pozah, gzip CSV](poses-errors.csv.gz) · [mreže](maps/) · [prostorski seznam](objects.json) · [posamične trajektorije](trajectories/) · [preverjanje](validation.json).

Qwen faza ponovno uporablja 15 preverjenih celotnih voženj iz 25.11.26 in ponovno izračuna njihove metrike na novi maski. Vsaka nova konfiguracija se požene enkrat. Gemma ohrani iste zaznave Florence, maske SAM, časovne asociacije in nastavitve; zamenja klasifikacijo ter ponovno zgradi odvisne filtre, mreže in sezname. Surove slike/maskni predpomnilnik/podvojeni vmesni teki ostanejo lokalno.

Pred objavo je bilo izločenih šest tehnično neveljavnih bonusnih voženj: dodaten pogoj sprejetega popravka je nenamerno spreminjal štetje močnih podpor. Regresija zdaj izrecno pokrije podporo med potrjevanjem. Končne vožnje uporabljajo enako LiDAR-štetje kot adaptive_lidar; pragovi ostanejo isti in slikovna inferenca ni ponovljena. [Popravek in izključeni teki](../technical-correction.json).

AMCL iz obstoječih rezultatov prejme GT začetno pozo in ni neposredno primerljiv s tem neznanim začetkom; ni vključen v lestvico. Podatki LILocBench, Trekel et al., CC BY-NC-SA 4.0.

## Sklep na trikamerni mreži

Izhodišče doseže 4984/6748, adaptive_lidar 3216/6748. Bonus: front_1hz: 4197/6748 (62.20 %); three_1hz: 4403/6748 (65.25 %); three_5hz: 3481/6748 (51.59 %). Razlike veljajo za ta zamrznjeni enkratni preizkus; višja zahtevana frekvenca sama ne zagotavlja boljše lokalizacije.

Qwenova primerjalna osnova je zamrznjena na prvi objavljeni commit 693c8b0b8f3ba7ec9d145128c51d29a913e3164d. Povzetek in celotni CSV poz sta iz te objave, ne iz pozneje spremenljivih lokalnih vmesnih datotek. Pozno končani stari delavec je prepisal en lokalni predpomnilnik; ta je izločen. Objavljeni Qwenovi rezultati in pragovi ostanejo nespremenjeni. [Zamrznjena osnova](frozen-publication.json) · [tehnični zapis](../technical-correction.json).
