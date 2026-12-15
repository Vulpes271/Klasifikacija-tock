# LILocBench – zbirne meritve

## Sledenje v smeri članka

Pri sledenju na uradnem zemljevidu iz vožnje `mapping` je testna vožnja
`lt_changes_0`. Projektni [preizkus s surovimi in filtriranimi skeni][forward]
se primerja s tabelo III članka Trekel in sod.
[*Benchmark for Evaluating Long-Term Localization in Indoor Environments Under
Substantial Static and Dynamic Scene Changes*][paper] (IROS 2025).
V [preizkusu dveh lastnih mrež][maps] je bil filter uporabljen pri gradnji
zemljevida, lokalizator pa je prejel surove skene.

## Obratni preizkus

[Rezultati](obratni-preizkus.csv) in [protokol](obratni-protokol.json) za
zemljevide in modele iz vožnje `lt_changes_0` ter lokalizacijo na ločeni
statični vožnji `static_0`. Obdelanih je vseh 8.982 skenov. Delež pravilnih poz
se vrednoti na skupni maski 6.748 referenčnih poz. Pravilna poza zahteva napaki
položaja pod 10 cm in zasuka pod 4 stopinje hkrati. Prazna celica pomeni, da
metrika za postopek ni bila določena.

Globalni uspeh označuje pravilnost prve konvergence pri neznani začetni pozi.
Čas konvergence izhaja iz časovnih žigov tipala in vključuje tudi napačne
konvergence. Obe merili opisuje tabela II članka. Nove meritve v obratni smeri
so bile izvedene v okviru projekta z metodami AMCL, SRRG-Loc, LocNDF in ENM-MCL.
Vrstica `verified_reference` navaja projektni prilagodljivi LiDAR na Gemmini
mreži iz sprednje kamere. Za isto ocenjevalno masko so na voljo tudi izidi
[Gemminega popravljanja filtra in sledenja][gemma] ter
[Qwenovega uteževanja s semantičnim bonusom][qwen].

## Kartiranje in lokalizacija z odometrijo

- [Kontekstno kartiranje](kontekst-kartiranje.json) povzema gradnjo mreže iz celotne vožnje `lt_changes_0`. Pri gradnji je nastalo 488 prostorsko povezanih hipotez s podporo več kamer. Pri izločanju LiDAR-zadetkov so zaščiteni dokazi o stalnih površinah.
- [Parna primerjava](kontekst-primerjava.csv) uporablja isti lokalizator z odometrijo in surovim LiDAR-jem na trikamerni mreži po slikah ter na kontekstni mreži. `independent` označuje test na ločeni vožnji.
- [Primerjava mrež](primerjava-mrez.csv) prikazuje rezultate lokalizatorja z odometrijo, tudi s potrjevanjem oddaljene poze, na osnovni trikamerni, očiščeni in [verjetnostni mreži][probability]. Vrstice so za primarno masko vsake vožnje.
- [Prilagodljivi LiDAR](prilagodljivi-lidar.csv) uporablja kolesno odometrijo za napoved in ujemanje 2D LiDAR skena z mrežo za popravek. Šibko ujemanje ima majhno utež, zaporedna močna ujemanja dobijo večjo utež, zavrnjen popravek pa pusti odometrijsko napoved. `adaptive` označuje primerjavo različnih mrež, `edges` preizkus zaščite robov in prostorske podpore.

## Globalni preizkus na vožnji s spremembami

[Rezultati](globalni-preizkus.csv) uporabljajo `lt_changes_0` pri gradnji mreže
ali modela in pri lokalizaciji. Ocenjeni so po merilu prve konvergence iz
tabele II članka, kjer je zemljevid v osnovni smeri zgrajen iz vožnje `mapping`.

[forward]: ../../docs/lilocbench-full/README.md
[maps]: ../../docs/lilocbench-filtered-map/README.md
[paper]: https://www.ipb.uni-bonn.de/wp-content/papercite-data/pdf/trekel2025iros.pdf
[gemma]: ../26.11.26/05_front_primary_gemma/README.md
[qwen]: ../26.11.26/qwen/README.md
[probability]: ../probability-map-v1/README.md
