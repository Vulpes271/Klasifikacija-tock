# Preverjanje samostojnega paketa — 27. 11. 2026

Izvorni repozitorij ostane nedotaknjen. Novi paket izhaja iz f338c86 in štirih izrecno popisanih lokalnih odvisnosti. Pred objavo je preverjen v novem lokalnem klonu; zapisi so v `repro/validation/`.

Preverjeno:

- Zgradijo se CPU, Florence, SAM 2.1 in AMCL slike iz priloženih Dockerfile; brez starega `:local`.
- AMCL in map server iz javnega source commita poročata 1.3.12. Izvorna binarna paketa nista več na apt strežniku; gradnja iz vira to odvisnost odpravi.
- RTX 5090, gonilnik 610.57.04; CUDA izračun v novi sliki deluje.
- Florence in SAM uteži so na novo prenesene iz javnih virov in SHA-256 preverjene. En dejanski Florence opis ter SAM maska sta uspešno izračunana.
- 111 regresijskih testov brez napak in preskokov.
- Vseh 48 konfiguracij 26. novembra, 22 vrstic Qwen/Gemma primerjave, 8.982 časovnih oznak na konfiguracijo, skupna maska N=6.748, n/N, manjkajoče ocene, RMSE in P95 so neodvisno preračunani iz koordinat.
- Posebej potrjeno: **5405, 4960, 3941, 5332 / 6748**.
- Starejše lokalizacijske tabele so preverjene iz ohranjenih koordinat: 80 parnih mapping zagonov, 280 reverse/forward AMCL zagonov, neodvisni matcherji, sledenje, potrjevanje, ablacije, časovne celice ter primerjava 25. novembra. Audit poroča točno število preverjenih vrstic/sklopov. Objavljene geometrijske in inferenčne auditne tabele so dodatno preverjene s kontrolnimi vsotami; popolna ponovna izpeljava teh tabel zahteva surove podatke in modele.
- Kratka dejanska lokalizacija: 120 skenov za glavni `gemma/three/adaptive_objects_bonus/front_1hz` in za `corrected_tracking/adaptive_lidar`; brez GT inicializacije in resetov.
- Obnovljeni grafi osnovnih Qwen/Gemma konfiguracij ter štirih front-primary različic iz shranjenih poz.
- Dokumentirani prenos in priprava petih surovih sekvenc sta uspešna; na novo pripravljena `static_0/raw.npz` in `lt_changes_0/raw.npz` sta bajtno enaka zamrznjenima vhodoma.
- Oba na novo prenesena 27B modela sta prestala po eno kratko besedilno klasifikacijo, s preverjenima digestoma, Q4_K_M in celotnim nalaganjem na GPU.
- Pet javnih ZIP in GT virov je dosegljivih. Manifesta obeh 27B modelov sta iz javnega Ollama registra prenesena in njuna polna digesta se ujemata s poročilom. Compose GPU konfiguracija je veljavna.

Niso ponovno izvedeni: dolga klasifikacija/segmentacija/sledenje celotnih sekvenc, vseh 48 novih polnih lokalizacijskih ponovitev ali celoten surovi orkestrator. Oba 27B modela sta na novo prenesena v ločeno Ollama prostornino in preverjena s polnima digestoma. Preverjen je tudi dokumentirani prenos in priprava vseh petih surovih sekvenc v novi delovni mapi. Za nov polni zagon so potrebni ti javni prenosi, internet, disk ter GPU po README. Zasebni nedostopni podatkovni paket ni potreben. Registrirani RGB-D ni na voljo in ni predpogoj: predpisani algoritem uporablja v protokolu dokumentirano ponovljeno opažanje.

To ločuje preverjeno ponovljivost shranjenih metrik in kratkih izračunov od še neizvedene večurne nove inference. Pričakovane objavljene številke veljajo za zamrznjene vhode; sveže generacije in izmerjene zakasnitve lahko spremenijo izid novega surovega zagona.

Pri izrisu se je en poskus v Python 3.14 končal s kodo 139; ponovitev z diagnostiko je uspela, brez ugotovljenega vzroka. Končni dokumentirani ukaz zato uporablja ločeno pripeto Python 3.11/Matplotlib 3.9.2 okolje Florence, brez GPU-ja in brez uteži. Numerična lokalizacija ohrani izvirni Python 3.14.4/NumPy 2.3.5/SciPy 1.16.3.
