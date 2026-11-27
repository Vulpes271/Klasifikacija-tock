# Gemma: prednost sprednje kamere pri gradnji zemljevida

Isti prilagodljivi LiDAR (`adaptive_lidar`, brez online semantičnega bonusa), isti surovi skeni `static_0`, kolesna odometrija, nastavitve in neznana začetna poza. Vse različice predvajajo **8.982 skenov brez resetov**. Primarni uspeh zahteva **<10 cm in <4° hkrati** na istih **6.748** referenčnih pozah iz [zamrznjene maske](../evaluation-mask.csv); imenovalec se zaradi manjkajočih ocen ne zmanjša. Hodnik je isti `visited_region=corridor` znotraj te maske: **3.722 poz**. Sobe, ki jih je mapiranje videlo le od zunaj, niso v imenovalcu.

| Zemljevid | Uspeh n/N | % | Napake >1 m v hodniku | Manjkajoče v hodniku | Stranski predlogi, blokirani s fixed-front | RMSE cm / ° | P95 cm / ° |
|---|---:|---:|---:|---:|---:|---:|---:|
| Enokamerni | 5405/6748 | 80.10 | 155 | 3 | — | 43.65 / 3.31 | 22.40 / 6.34 |
| Sedanji trikamerni | 4960/6748 | 73.50 | 537 | 3 | 3436 | 212.13 / 31.24 | 646.18 / 32.71 |
| Popravljeni filter | 3941/6748 | 58.40 | 1301 | 3 | 163283 | 533.96 / 27.89 | 1388.32 / 81.73 |
| Popravljeni + sledenje | 5332/6748 | 79.02 | 46 | 3 | 169284 | 35.37 / 2.18 | 37.20 / 5.07 |

Napake >1 m so **število ocenjenih poz**, ne število ločenih dogodkov. Ločene epizode, skupne manjkajoče ocene in prvi dogodki so v [summary.csv](summary.csv). Veto šteje vsak LiDAR-žarek v posameznem skenu enkrat, tudi če ga predlagata obe stranski kameri. V stolpcu so vsi stranski predlogi, ki jih blokira veljaven fixed-front, tudi še nepotrjeni; zato niso vsi nova razlika proti staremu filtru. Sedanja trikamerna različica ima prikazan že obstoječi neposredni veto. [Razčlenitev po skenih](filter-by-scan.csv) loči neposredne in dodatne prostorske blokade ter že potrjene blokirane predloge.

## Diagnostika pred popravkom

Prva hodniška napaka >1 m je pri skenu 570 oziroma 38.00 s. Toda napačna **globalna potrditev** se zgodi že pri skenu 388, 25.87 s, v sobi zunaj skupne maske; ob vrnitvi v hodnik je poza že napačna. To se vidi v [dogodkih in utežeh](diagnostic-events.csv). Stari filter nima nobene odstranitve istega žarka ob sočasni front-fixed oznaki: neposredni veto je že deloval. Razlika novega pravila je predvsem prostorska/medčasovna zaščita in potrditev stranskih predlogov.

V krogu 3 m okoli prve hodniške napake stari stranski dodatek odstrani 7575 dodatnih zadetkov: 6746 se ujema z neodvisno referenčno geometrijo, 825 je odvečnih v potrjeno prostem prostoru. Ujemanje z referenco še ne dokazuje, da gre za steno: tudi premičen predmet je lahko na isti površini kot referenčni zadetki. Izris in štetje kažeta izgubo uporabnih značilk; ne dokazujeta, da je filter edini vzrok napačne globalne potrditve zunaj pokritosti.

**`static_0` skeni so pri vseh štirih lokalizatorjih surovi: tam ni odstranjenih LiDAR-točk.** Diagnostične maske ter zelene/rdeče točke so zato iz **gradnje `lt_changes_0`**, v sorodni legi oziroma iz pogledov z največ stranskimi odstranitvami referenčnih zadetkov v okolici. Naslov vsake slike loči query in mapping indeks ter razdaljo med legama. Referenčne poze so uporabljene samo za vrednotenje in izbor teh diagnostičnih parov, ne za pravila filtriranja. [Pari in način izbora](diagnostic-pairs.csv).

![Prvi dogodki](diagnostics/first-departure-errors.png)
![Surovi query skeni](diagnostics/raw-query-scan-alignment.png)
![Stranski pogled in ohranjeni/odstranjeni zadetki](diagnostics/12-side_deletion_left_0-comparison.png)

## Popravljeni pravili

Ponovno so uporabljene **iste Gemmine oznake, Florence zaznave in SAM maske vseh treh kamer**. Ni novih klicev Gemme, Qwena, Florence ali SAM slikovne segmentacije. Nov GPU izračun je samo SAM 2.1 Hiera Small **VideoPredictor**. Registrirana RGB-D globina lokalno ni na voljo in ni nadomeščena z domnevno RGB-D globino iz LiDAR-ja.

Zanesljiva maska ima SAM score ≥0,85, ≥80 pikslov in enotno veljavno Gemmino oznako. Fixed s sprednje kamere ohrani žarek neposredno, prek prostorsko povezane površine do 15 cm ali prek povezanega ID-ja predmeta. To je konservativen offline veto čez celotno mapiranje in velja tudi za druge predloge odstranitve. Prvotne front odstranitve so osnova; stranski dodatek mora biti v prej dovoljenih trikamer­nih predlogih, imeti sklenjeno najbližjo LiDAR-skupino in **dve resnični zanesljivi zaznavi iste prostorske hipoteze** vsaj 0,5 s narazen iz položajev kolesne odometrije vsaj 0,3 m narazen. Pred tem se točke ohranijo; prejšnjih odstranitev ne uveljavimo za nazaj. Hipoteza se poveže po razredu in razdalji ≤0,6 m; dvoumne povezave se razcepijo. Podpora ima ≥3 zadetke, razmik sosednjih do 0,15 m, razpon razdalj ≤0,4 m in polmer ≤0,5 m. Točke dlje kot 0,8 m od sidra predmeta ostanejo, da maska ne izloči stene za njim.

Sledenje ohrani isti ID med odseki do 0,6 s in razširi maske na obstoječe vmesne slike. Ob izginotju ali zdrsu se ustavi (≥80 pikslov, sosednji IoU ≥0,25, sprememba površine 0,5–2×). Oznaka fixed-front ostane pri ID-ju. Propagacija nikoli ne poveča števila neodvisnih potrditev; za stranske odstranitve velja ista realna ponovitev. Front-fixed propagacija lahko dodatno obnovi geometrijo. Izvedenih je 1341 odsekov. Identitete so prostorske hipoteze, ne ročno potrjene fizične instance.

![Trajen fixed ID](diagnostics/track-id-fixed.png)
![Trajen stranski ID](diagnostics/track-id-side_movable.png)

## Zemljevidi in poti

![Zemljevidi](maps.png)
![Trajektorije](trajectories.png)

Enaka lestvica položajne napake **0 cm zeleno → 30 cm rdeče**; večje napake so nasičene. Tanka črna je referenca, polna barvna črta je v skupni maski, črtkana izven nje. Osi so skupne vsem štirim različicam; odkloni niso odrezani. Poze niso naknadno poravnane na referenco.

[Vsi diagnostični izrisi po treh kamerah](diagnostics/) · [mreže PNG/YAML/NPY](new/maps/) · [CSV po vseh pozah, gzip](poses-errors.csv.gz) · [povzetek](summary.csv) · [objekti in neodvisna opažanja](objects.json) · [pragovi zamrznjeni pred novima vožnjama](protocol.json) · [preverjanje](validation.json).

Enokamerni in obstoječi trikamerni prehod sta preverjeno ponovno uporabljena iz objave 7306a9c; obe novi konfiguraciji imata po en celoten prehod po kratkem tehničnem preizkusu. Isti tracker, potrjevanje globalnih predlogov, odometrija in začetni pogoji. Meritev je en parni preizkus; nova pravila niso prilagojena doseženim rezultatom. Časi CPU, ponovna uporaba, RMSE in P95 so v CSV; [GPU čas sledenja](02_tracking/gpu-runtime.json). Surovi podatki in maske ostanejo lokalno. Podatki LILocBench, Trekel et al., CC BY-NC-SA 4.0.

## Sklep

- **Popravljeni filter**: -15.10 odstotne točke proti sedanjemu trikamernemu zemljevidu; hodniške napake >1 m 537 → 1301. Iz zemljevida je izločenih 2642 zadetkov. Zaščita fixed-front je izrazito konservativna in lahko poleg referenčne geometrije ohrani tudi neželeno pohištvo.
- **Popravljeni + sledenje**: +5.51 odstotne točke proti sedanjemu trikamernemu zemljevidu; hodniške napake >1 m 537 → 46. Iz zemljevida je izločenih 2372 zadetkov. Zaščita fixed-front je izrazito konservativna in lahko poleg referenčne geometrije ohrani tudi neželeno pohištvo.
