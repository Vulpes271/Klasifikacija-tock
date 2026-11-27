# Gemma: adaptive_objects_bonus

[Skupni zamrznjeni protokol](../protocol.json) · [maska po pozah](../evaluation-mask.csv) · [maska in obe referenčni poti](../evaluation-mask.png).

Celotna vožnja `static_0`: 8.982 skenov, isto zaporedje, kolesna odometrija in neznana začetna poza, brez ponovne inicializacije. Referenca ni vhod lokalizatorja. Primarni imenovalec je **6.748** istih referenčnih poz v skupno znani geometriji ter hodniku/sobah, v katere je robot dejansko zapeljal pri mapiranju `lt_changes_0` in pri testu. Meje prostorov so določene iz tlorisa in referenčnih poti pred izračunom novih uspešnosti. Sobe, opažene samo od zunaj, niso vključene. Maska je konzervativna, ročno opisana s pravokotniki v protokolu; ni trditev o samodejni segmentaciji sob. Iz prejšnjih 7.550 poz je izločenih 802. Ista maska in pragovi veljajo za Qwen in Gemmo. Manjkajoča ocena je neuspeh; RMSE/P95 veljata za razpoložljive ocene.

**Bonus:** močne LiDAR-podpore štejejo v isto zaporedje kot pri adaptive_lidar, tudi med potrjevanjem predloga; samo sprejet popravek sme premakniti pozo. Pet zaporednih močnih ujemanj čez vsaj 0,20 s dvigne utež na 0,8 brez zahteve po predmetih. Pred tem je utež 0,1; samo sprejet močan popravek in prostorsko ujemanje vsaj dveh zanesljivih fixed predmetov jo dvigneta na 0,3. Zavrnjen popravek uporablja samo odometrijo. Ob neznanem začetku prva globalno potrjena LiDAR poza vzpostavi koordinatni sistem; odometrijski izvor se ne obravnava kot znana globalna poza. [Dva regresijska testa](../test_bonus.py).

Stare metode ostanejo nespremenjene. Na vseh petih mrežah so primerjane štiri metode; semantični metodi uporabljata sprednjo kamero pri 1 Hz, baseline in adaptive_lidar pa slik ne uporabljata; dodatno je bonus na trikamerni mreži primerjan s tremi zaporednimi kamerami pri 1 in 5 Hz. Sveže native Florence `<OD>` zaznave, SAM 2.1 in kalibrirane LiDAR-skupine uporabljajo iste štiri vrste kot prej (door/window/radiator/cabinet). Predmeti so prostorske hipoteze površin, združene po razredu in bližini; niso ročno potrjene fizične identitete. Šibka semantika ne preprečuje okrevanja LiDAR-ja.

| Mreža | Lokalizator | Kamere | Uspeh n/N | % | Manjkajoče | RMSE cm / ° | P95 cm / ° |
|---|---|---|---:|---:|---:|---:|---:|
| original | baseline | front_1hz | 4496/6748 | 66.63 | 3 | 250.12 / 19.86 | 481.23 / 12.86 |
| original | adaptive_lidar | front_1hz | 3970/6748 | 58.83 | 3 | 174.76 / 4.67 | 386.13 / 10.55 |
| original | adaptive_objects | front_1hz | 2271/6748 | 33.65 | 3 | 203.58 / 9.09 | 430.04 / 16.53 |
| original | adaptive_objects_bonus | front_1hz | 4678/6748 | 69.32 | 3 | 102.43 / 2.29 | 366.46 / 5.42 |
| front | baseline | front_1hz | 5373/6748 | 79.62 | 3 | 133.27 / 6.84 | 32.67 / 5.75 |
| front | adaptive_lidar | front_1hz | 5405/6748 | 80.10 | 3 | 43.65 / 3.31 | 22.40 / 6.34 |
| front | adaptive_objects | front_1hz | 3735/6748 | 55.35 | 3 | 199.07 / 8.61 | 444.32 / 19.28 |
| front | adaptive_objects_bonus | front_1hz | 5108/6748 | 75.70 | 3 | 183.82 / 2.87 | 227.62 / 6.34 |
| three | baseline | front_1hz | 4881/6748 | 72.33 | 3 | 167.28 / 14.14 | 309.15 / 9.25 |
| three | adaptive_lidar | front_1hz | 4960/6748 | 73.50 | 3 | 212.13 / 31.24 | 646.18 / 32.71 |
| three | adaptive_objects | front_1hz | 1353/6748 | 20.05 | 3 | 453.11 / 34.71 | 1020.55 / 72.86 |
| three | adaptive_objects_bonus | front_1hz | 5090/6748 | 75.43 | 3 | 211.97 / 31.16 | 646.18 / 32.71 |
| three | adaptive_objects_bonus | three_1hz | 4487/6748 | 66.49 | 3 | 207.72 / 31.30 | 644.89 / 32.71 |
| three | adaptive_objects_bonus | three_5hz | 4845/6748 | 71.80 | 3 | 212.21 / 31.22 | 646.18 / 32.71 |
| tracked | baseline | front_1hz | 4116/6748 | 61.00 | 3 | 409.02 / 17.56 | 814.36 / 6.44 |
| tracked | adaptive_lidar | front_1hz | 4334/6748 | 64.23 | 3 | 50.31 / 3.91 | 94.82 / 7.38 |
| tracked | adaptive_objects | front_1hz | 3889/6748 | 57.63 | 3 | 117.44 / 7.35 | 268.52 / 19.16 |
| tracked | adaptive_objects_bonus | front_1hz | 3842/6748 | 56.94 | 3 | 142.85 / 3.31 | 220.40 / 7.74 |
| empty | baseline | front_1hz | 5308/6748 | 78.66 | 3 | 324.46 / 31.21 | 46.31 / 4.52 |
| empty | adaptive_lidar | front_1hz | 5283/6748 | 78.29 | 3 | 51.11 / 3.47 | 43.20 / 4.12 |
| empty | adaptive_objects | front_1hz | 4506/6748 | 66.78 | 3 | 72.51 / 3.87 | 172.88 / 8.96 |
| empty | adaptive_objects_bonus | front_1hz | 5283/6748 | 78.29 | 3 | 51.09 / 3.46 | 43.33 / 4.20 |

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

Izhodišče doseže 4881/6748, adaptive_lidar 4960/6748. Bonus: front_1hz: 5090/6748 (75.43 %); three_1hz: 4487/6748 (66.49 %); three_5hz: 4845/6748 (71.80 %). Razlike veljajo za ta zamrznjeni enkratni preizkus; višja zahtevana frekvenca sama ne zagotavlja boljše lokalizacije.

## Gemmina gradnja

Gemma je dala 6247/6565 veljavnih strukturiranih odgovorov; neveljavni odgovori ostanejo uncertain in ne povzročijo odstranitve. Ponovno je uporabljenih 64 podpisanih zapisov. Klasifikacija in njen izvoz sta trajala 6.03 h; to je offline priprava zemljevida, ne online zakasnitev. Štiri neodvisne zahteve, 8192 tokenov konteksta na zahtevo, isti pozivi, vzorčenje in seme. Končni poenoteni seznam ima 3290 prostorskih hipotez, od tega 523 zanesljivo lociranih fixed. Začetna agregacija pred poenotenjem je ločeno označena v build-audit.json.

[Klasifikacija](classification-audit.json) · [končni seznam — pregled](objects-audit.json) · [nova geometrija](map-build-audit.json) · [ponovna uporaba geometrijsko enakih voženj](reuse-audit.json) · [zagon izvajalnika](runtime-startup.json).
