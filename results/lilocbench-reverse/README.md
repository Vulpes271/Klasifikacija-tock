[**Prečiščeno poročilo z zemljevidi in potmi**](../../docs/lilocbench-reverse/README.md) · [**PDF**](../../docs/lilocbench-reverse/porocilo.pdf)

Spodaj je celotni tehnični izpis vseh primerjav; glavni pregled običajnega AMCL brez premostitve je v zgornjem poročilu.

---

# LILocBench: zaključen obratni preizkus

Zaključenih je vseh **280/280** zagonov AMCL. Semena 42–51; povprečje ± populacijski standardni odklon. Manjkajoča ocena ob veljavnem GT šteje kot neuspeh.

**Podatkovna omejitev:** isti prostor je potrjen s kalibracijo, skupnim GT in slikami. `lt_changes_0` ima dodano škatlo in prestavljeno pohištvo. `static_0` in neodvisni `mapping` sta osnovni stanji z običajnim pohištvom; ne predstavljata potrjeno povsem prazne sobe ali kontroliranega para pred/po odstranitvi vseh predmetov.

[Preverjanje sobe in pogledov](room-pair-evidence.png) · [Protokol](protocol.json) · [Vse metrike](metrics.json) · [Parne razlike](paired-effects.json)

## Obratna lokalizacija: originalni static_0 skeni

| Zemljevid | Položaj <10 cm [%] | Orientacija <4° [%] | Oba [%] |
|---|---:|---:|---:|
| Polna vožnja, brez filtra | 46.49 ± 15.47 | 65.43 ± 16.65 | 43.71 ± 14.34 |
| Polna vožnja, sprednja kamera | 44.37 ± 15.67 | 65.05 ± 13.23 | 41.89 ± 14.55 |
| Polna vožnja, tri kamere | 47.83 ± 11.70 | 68.38 ± 8.46 | 45.25 ± 11.18 |
| Neodvisni osnovni mapping | 93.21 ± 0.35 | 95.24 ± 0.50 | 89.40 ± 0.56 |

## Lokalizacija lt_changes_0 na neodvisnem osnovnem zemljevidu

| Vhodni skeni | Položaj <10 cm [%] | Orientacija <4° [%] | Oba [%] |
|---|---:|---:|---:|
| Polna vožnja, brez filtra | 66.20 ± 0.93 | 74.60 ± 1.52 | 62.19 ± 1.16 |
| Polna vožnja, sprednja kamera | 66.45 ± 1.18 | 74.21 ± 1.33 | 62.57 ± 1.02 |
| Polna vožnja, tri kamere | 65.41 ± 2.72 | 78.73 ± 1.32 | 61.87 ± 2.73 |

![Zemljevidi](maps-comparison.png)

## Geometrija proti static_0

Evklidska toleranca je 10 cm pri vseh variantah. Primarni imenovalec so ohranjeni zadetki. Odvečna točka mora ležati v referenčno potrjenem prostem prostoru. Neopaženo in opaženo, a neujemajoče se/zasedeno, ostajata ločeni kategoriji.

| Območje / filter | Točke | Ujemanje [%] | Odvečno v prostem [%] | Neopaženo [%] | Drugo opaženo [%] | Manjkajoča referenca, sekundarno [%] |
|---|---:|---:|---:|---:|---:|---:|
| whole / original | 5278495 | 91.53 | 7.22 | 1.17 | 0.09 | 22.05 |
| whole / front | 5136836 | 91.93 | 6.86 | 1.12 | 0.08 | 22.06 |
| whole / three | 4967857 | 92.69 | 6.27 | 0.97 | 0.07 | 22.09 |
| room / original | 974013 | 74.59 | 19.28 | 5.68 | 0.45 | 20.60 |
| room / front | 931408 | 75.30 | 18.73 | 5.54 | 0.43 | 20.60 |
| room / three | 840801 | 77.90 | 16.67 | 5.04 | 0.39 | 20.64 |

Stranski kameri geometrijsko dodatno pokrijeta **1,909,354** zadetkov; z veljavnimi maskami dodatno pokrijeta **937,448**. Dodatno odstranita **176,344**, hkrati pa zaščitita **7,209** zadetkov, ki bi jih odstranila sprednja kamera. Unija je šteta po ID-ju žarka.

![Geometrija sobe](geometry-room.png)
![Geometrija celote](geometry-whole.png)

## Premostitev z odometrijo

Prag je 100 veljavnih zadetkov. Sidro določa kovarianca AMCL (≤20 cm, ≤10°), brez GT. Med vrzeljo se LiDAR popravek preskoči. Umetne vrzeli pri 40 s, 90 s in 180 s trajajo 0,5 s, 1 s in 2 s. Običajni AMCL in premostitev dobita enake poškodovane skene. Čas stabilizacije zahteva vsaj sekundo neprekinjenega uspeha po vrzeli.

| Primer / način, umetne vrzeli | Položaj <10 cm [%] | Yaw <4° [%] | Oba [%] | Max napaka [cm / °] | Ponovno stabilizirane vrzeli | Povp. čas stabilizacije [s] |
|---|---:|---:|---:|---:|---:|---:|
| Naravne vrzeli | — | — | — | — | 0 zaznanih | — |
| reverse-original / standard | 48.08 | 59.62 | 48.08 | 543.57 / 44.90 | 26/30 | 24.76 |
| reverse-original / bridge | 42.31 | 75.19 | 42.31 | 438.23 / 20.94 | 27/30 | 15.92 |
| reverse-front / standard | 42.31 | 69.04 | 42.31 | 478.74 / 32.51 | 29/30 | 35.23 |
| reverse-front / bridge | 42.31 | 69.23 | 42.31 | 326.27 / 12.38 | 28/30 | 16.75 |
| reverse-three / standard | 42.31 | 46.92 | 42.31 | 396.19 / 25.11 | 26/30 | 19.35 |
| reverse-three / bridge | 42.31 | 63.27 | 42.31 | 385.40 / 17.23 | 23/30 | 15.76 |
| reverse-empty / standard | 100.00 | 82.31 | 82.31 | 5.39 / 4.81 | 30/30 | 0.09 |
| reverse-empty / bridge | 100.00 | 82.31 | 82.31 | 5.30 / 4.79 | 30/30 | 1.00 |
| forward-original / standard | 96.86 | 99.41 | 96.27 | 66.73 / 4.87 | 30/30 | 0.16 |
| forward-original / bridge | 100.00 | 100.00 | 100.00 | 9.95 / 2.81 | 30/30 | 0.38 |
| forward-front / standard | 96.27 | 96.67 | 95.69 | 14.65 / 4.66 | 30/30 | 0.02 |
| forward-front / bridge | 95.49 | 100.00 | 95.49 | 17.68 / 3.83 | 30/30 | 0.25 |
| forward-three / standard | 99.80 | 99.41 | 99.22 | 10.12 / 4.81 | 30/30 | 0.01 |
| forward-three / bridge | 97.84 | 100.00 | 97.84 | 12.08 / 2.81 | 30/30 | 0.32 |

Deleži v tej tabeli veljajo samo za vzorce med vrzelmi z GT; manjkajoče ocene so neuspeh. `gaps-evaluated.json` ločeno vsebuje najdaljše uspešno trajanje in razdaljo za vsako seme, razdalje iz GT, varen začetni odsek, neopaženi GT, vrzeli v sobi in neuspešne ponovne stabilizacije. Najdaljši preizkušeni umetni izpad je 2 s; iz njega ne sklepamo o daljših izpadih.

Pri izbranem pragu naravnih vrzeli ni bilo. Preizkus zato potrjuje le odziv na umetne vrzeli; uspešnosti naravne premostitve v sobi ni mogoče oceniti.

## Poti

Modra: ocena. Zelena: GT. Rdeča: neuspeh, tudi manjkajoča ocena. Oranžna: odometrijska premostitev. Prikazano je vnaprej določeno seme 42.

![reverse-original, naravni skeni](trajectory-reverse-original-natural-standard.png)

![reverse-original, umetne vrzeli in premostitev](trajectory-reverse-original-artificial-bridge.png)

![reverse-front, naravni skeni](trajectory-reverse-front-natural-standard.png)

![reverse-front, umetne vrzeli in premostitev](trajectory-reverse-front-artificial-bridge.png)

![reverse-three, naravni skeni](trajectory-reverse-three-natural-standard.png)

![reverse-three, umetne vrzeli in premostitev](trajectory-reverse-three-artificial-bridge.png)

![reverse-empty, naravni skeni](trajectory-reverse-empty-natural-standard.png)

![reverse-empty, umetne vrzeli in premostitev](trajectory-reverse-empty-artificial-bridge.png)

![forward-original, naravni skeni](trajectory-forward-original-natural-standard.png)

![forward-original, umetne vrzeli in premostitev](trajectory-forward-original-artificial-bridge.png)

![forward-front, naravni skeni](trajectory-forward-front-natural-standard.png)

![forward-front, umetne vrzeli in premostitev](trajectory-forward-front-artificial-bridge.png)

![forward-three, naravni skeni](trajectory-forward-three-natural-standard.png)

![forward-three, umetne vrzeli in premostitev](trajectory-forward-three-artificial-bridge.png)

Ponovitev: `MPLCONFIGDIR=/tmp/mpl-lilocbench python3 maintenance/run_reverse_experiment.py`.
Podatki in zemljevidi: Trekel et al., LILocBench, IROS 2025, CC BY-NC-SA 4.0. [Uradni opis podatkov](https://www.ipb.uni-bonn.de/html/projects/localization_benchmark/).
