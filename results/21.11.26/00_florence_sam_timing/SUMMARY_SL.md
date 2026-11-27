# Florence-2 grounding → SAM 2: izpis za mentorja

Na **NVIDIA GeForce RTX 5090** smo obdelali **10 časovno usklajenih vzorcev** iz problematične sobe `static_0` (ROI `[5.0, -10.8, 13.8, -5.0]` m). Iste sprednje slike so najprej obdelane samostojno, nato skupaj s pripadajočima stranskima slikama. Tri kamere se izvajajo **zaporedno na enem GPU**, brez paketne ali vzporedne obdelave. Največji razmik kamer je 44,17 ms.

| Način | Grounding mediana / P95 [s] | SAM mediana / P95 [s] | Skupaj mediana / P95 [s] |
|---|---:|---:|---:|
| Sprednja kamera | 0.183 / 0.207 | 0.039 / 0.083 | 0.245 / 0.262 |
| Vse tri kamere | 0.554 / 0.575 | 0.147 / 0.190 | 0.700 / 0.750 |

Florence-2 izvede tri ločene grounding klice za znane premične vrste **chair, table, box**; SAM 2.1 Hiera Small iz okvirjev pripravi maske. Brez Qwena. Za 10 sprednjih slik je vrnjenih 32 regij/mask, za 30 slik treh kamer 94; to so zaznane regije, ne potrjeno različni fizični predmeti.

**Obseg meritve:** od že dekodirane RGB slike v RAM prek priprave Florence vhoda, groundinga, razčlenitve in validacije okvirjev ter SAM `set_image` in segmentacije do polnoločljivostnih boolean mask v CPU pomnilniku. CUDA je sinhronizirana. Skupni čas trojčka je izmerjen neposredno. Nalaganje modelov, enkratno ogrevanje, branje/dekodiranje slik, zapis datotek in izris so izključeni. Modela sta naložena in ogreta enkrat; merjene slike imajo svežo inferenco.

**Čas do maske še ne vključuje projekcije/filtriranja LiDAR zadetkov ali izračuna poze.** Tabela zato ne predstavlja časa celotnega lokalizacijskega koraka. Gre za majhen opisni test (N=10), brez ocene kakovosti zaznav ali lokalizacije.

Primeri okvirjev in mask istega vzorca: [spredaj](examples/camera_front-masks.jpg), [levo](examples/camera_left-masks.jpg), [desno](examples/camera_right-masks.jpg).

Viri: [per_sample.csv](per_sample.csv), [protocol.json](protocol.json), [environment.json](environment.json). Izpis je preračunan iz shranjenih podatkov; za pripravo niso bili ponovno zagnani modeli.
