# Pilot lokalizacije s seznamom predmetov

Že izvedeni pilot na veji `lilocbench-filtered-map`: zemljevid iz `lt_changes_0`, lokalizacija na `static_0`, problematična soba ROI `[5.0, -10.8, 13.8, -5.0]` m. Ob objavi ni bilo novih modelskih klicev ali ponovitve lokalizacije.

## Seznam ob zemljevidu

[objects.json](objects.json) združuje **69,587 shranjenih opažanj** Florence-2, oznak Qwen in mask SAM 2.1 vseh treh kamer. Imena so poenotena; opažanja iste vrste z lego znotraj 0,6 m od sidra se združijo. Lego dajejo kalibrirani LiDAR zadetki v maski, s časovno kompenzacijo po odometriji in mapirnimi GT pozami. Konflikt fixed/movable je označen kot uncertain; nezanesljiva lega je označena oziroma manjka. ID pomeni hipotezo, ne potrjene fizične instance.

Nastalo je **4017 hipotez**, **1158** z dovolj podprto lego, med njimi **292 premičnih**; **52** hipotez ima konfliktne oznake. Novih klicev Qwena: **0**.

![Zemljevid s predmeti](map-objects.png)

## Uporaba in primerjava A/B

Iz zadnje zanesljive **ocenjene poze in odometrije** se izberejo do tri bližnje premične vrste za sprednjo kamero. Florence-2 jih išče po celotni sveži sliki, zato shranjena lega ne omejuje zaznave premaknjenega predmeta; SAM izdela nove maske. Ob negotovi pozi/maski, zastarelosti ali nepotrjeni globini ostane surovi sken. Uporabljeni so le rezultati z zaključeno inferenco do časa skena; GT `static_0` je samo za evalvacijo in ilustracije.

- **A:** obstoječi filtrirani zemljevid iz `02_tracking/maps/tracked` in surovi skeni.
- **B:** isti zemljevid in objektno voden filter skenov s konservativnim globinskim pogojem.

**B je zaradi manjkajoče lokalne registrirane RGB-D globine ohranil vse LiDAR točke. Učinek dejanskega filtriranja na lokalizacijo zato še ni bil preizkušen.** A je ponovno uporabljen po preverbi vhodov in nastavitev; B je predvajal vseh 8.982 skenov po vrsti, z isto odometrijo, začetnimi pogoji in lokalizatorjem, brez resetiranja ob vstopu v sobo. Ker je B ohranil skene, je bil slikovni načrt lahko sestavljen iz časovno predhodnih ocen A; identičnost vseh ocen in zastavic A/B je preverjena. Ob dejanskem izločanju ta bližnjica ne bi veljala.

## Rezultati

Istih **478 referenčnih poz** v zamrznjeni maski sobe. Uspeh: položaj **<10 cm in zasuk <4° hkrati**; manjkajoča ocena pomeni neuspeh.

| Različica | Uspeh n/N | Položaj RMSE / P95 [cm] | Zasuk RMSE / P95 [°] | Manjkajoče |
|---|---:|---:|---:|---:|
| A | 141/478 (29,50 %) | 550,42 / 766,99 | 72,20 / 96,52 | 0 |
| B | 141/478 (29,50 %) | 550,42 / 766,99 | 72,20 / 96,52 | 0 |

- Izločene točke: **0**; skeni z dejansko uporabljenim filtrom: **0/8.982 (0 %)**.
- Osveževanje: nominalno **1 Hz**; **376 svežih sprednjih slik**, efektivno **0,628 Hz** po preskokih zaradi poze/seznama.
- Slika → pripravljena 2D maska: mediana **0,274 s**, P95 **0,300 s** na RTX 5090. Nalaganje, ogrevanje, branje/dekodiranje in zapis so izključeni. Čas do globinsko potrjene maske za izločanje **ni na voljo**; to tudi ni čas izračuna poze.

![Trajektoriji A in B se prekrivata](trajectories-ab.png)

[Graf napak](errors-room.png) · [Primeri mask in ohranjenih LiDAR točk](examples/). Na primerih so kandidati v maski rumeni, druge ohranjene točke cian; odstranjenih točk je nič.

**Sklep:** A in B sta identična. Pilot pokaže pripravo seznama, izbiro vrst, svežo inferenco in časovno razpoložljivost; zaradi manjkajoče RGB-D globine ne omogoča sklepa o koristi dejanskega izločanja za lokalizacijo.

## Datoteke

[objects.json](objects.json) · [Native zemljevid](maps/tracked/) · [CSV povzetek](localization.csv) · [Povzetek JSON](summary.json).

[Opažanja predmetov](mapping-observations.csv) · [Slikovni dogodki in časi](image-events.csv) · [Filtriranje po skenih](scan-filtering.csv).

[A: vse poze](A-poses.csv) / [478 sobnih poz](A-room-poses.csv) · [B: vse poze](B-poses.csv) / [478 sobnih poz](B-room-poses.csv).

[Protokol](protocol.json) · [Preverjanje](validation.json) · [Okolje](image-environment.json) · [Revizija globine](depth-audit.json) · [Manifest objave](publication-manifest.json).

Pripadajoča koda: [gradnja seznama](object_map.py), [izbira vrst](online_plan.py), [Florence/SAM](image_worker.py), [predvajanje](replay.py), [evalvacija](finish.py), [preverjanje obstoječih CSV](validate.py). Ponovitev potrebuje lokalne vhodne podatke. Surovi skeni/slike, maske, modelski izhodi in predpomnilniki ostanejo lokalno; objavljeni so že izračunani rezultati in koda.

LILocBench: Trekel et al., IROS 2025, CC BY-NC-SA 4.0.
