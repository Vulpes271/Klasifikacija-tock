# Mini preizkus izločanja LiDAR zadetkov

Istih **10 skenov `static_0`** kot v [časovnem testu](../00_florence_sam_timing/protocol.json), po **tri kamere**. Uporabljenih je vseh **94 lokalnih SAM mask** iz načina `three` ter isti shranjeni grounding okvirji in RGB posnetki. Brez novih modelskih klicev, prenosov podatkov, novih razredov ali izračuna poze.

## Primerjava odstranjevanja

| Vzorec | Scan index | Veljavni zadetki | Izločeni: okvir | Izločeni: SAM | Izločeni: SAM + RGB-D |
|---|---:|---:|---:|---:|---:|
| 0 | 3540 | 811 | 269 | 159 | 0 |
| 1 | 3600 | 808 | 226 | 164 | 0 |
| 2 | 3645 | 806 | 197 | 186 | 0 |
| 3 | 3705 | 811 | 208 | 205 | 0 |
| 4 | 3765 | 811 | 308 | 310 | 0 |
| 5 | 3810 | 810 | 86 | 60 | 0 |
| 6 | 3870 | 811 | 191 | 145 | 0 |
| 7 | 3945 | 802 | 116 | 42 | 0 |
| 8 | 3990 | 809 | 307 | 271 | 0 |
| 9 | 4050 | 789 | 120 | 110 | 0 |
| **Skupaj** | | **8068** | **2028** | **1652** | **0** |

[CSV po skenih](per_scan.csv) · [CSV po kamerah](per_camera.csv) · [CSV po izvornih LiDAR žarkih](per_beam.csv).

Kamere se združijo z logičnim OR na **izvornih ID-jih žarkov**, zato se vsak zadetek istega skena šteje največ enkrat. Od vsote števil po kamerah je pri okvirjih odštetih 35 podvojenih pogledov, pri SAM pa 20. Invalidni dosegi se ne štejejo med veljavne in niso odstranjeni. Enako mesto iz različnih skenov pomeni različna surova zadetka.

Okvir uporabi vidne UV koordinate znotraj native pravokotnika; SAM uporabi originalno masko v `floor(UV)` pikslu, brez erozije ali vsiljenega preseka z okvirjem. SAM maska lahko sega izven okvirja, zato njena množica odstranitev ni vnaprej prisiljena v podmnožico bbox. To ni preverjanje semantične pravilnosti zaznav.

## RGB-D: podatki manjkajo, zadetki ostanejo

Lokalni pregled vseh `static_0` map pod `data/` in `results/` **ni našel nobene mape z globinskimi slikami**. V arhivskem indeksu globina obstaja, vendar ni lokalno izluščena in ni bila prenesena za ta test. Zato ni mogoče preveriti registrirane globine predmeta, njene enote, časovne veljavnosti in negotovosti. Manjkajo globinske slike, preverjene enote/veljavnost ter kalibrirana depth→color registracija na mestu LiDAR projekcije.

Tretja različica pravilno **ohrani vseh 8068 veljavnih zadetkov**. Njena ničelna odstranitev je izveden konservativni fallback ob manjkajoči globini, **ne dokaz kakovosti RGB-D filtra**. Ni uporabljena LiDAR skupina po razdalji kot nadomestilo za RGB-D. Pri morebitni bodoči dobavi globine so za odstranitev potrebni SAM kandidat, zanesljiva neodvisna globina in ujemanje z globino predmeta; negotovost vedno ohrani zadetek. Funkcijski test posebej preveri ohranitev negotovega ali globljega zadetka, a dejanska registracija RGB-D tukaj ni preizkušena.

## Dodaten čas na sken, vse tri kamere [ms]

| Korak | Mediana / P95 |
|---|---:|
| Projekcija LiDAR → tri kamere | 0.553 / 0.738 |
| Samo filtriranje po okvirjih | 0.040 / 0.733 |
| Samo filtriranje po SAM | 0.051 / 0.068 |
| Preverjanje RGB-D fallbacka | 0.005 / 0.010 |
| Projekcija + okvirji + združevanje | 0.596 / 1.474 |
| Projekcija + SAM + združevanje | 0.610 / 0.808 |
| Projekcija + SAM + RGB-D fallback + združevanje | 0.616 / 0.818 |

En kratek CPU prehod, N=10; P95 uporablja linearno interpolacijo. Ponovno je uporabljena obstoječa funkcija `localization_pilot.project_scan`: uradne ekstrinzike/intrinzike in časovna kompenzacija posameznega žarka s kolesno odometrijo, brez GT. Za točnih 30 parov slik in skenov ni shranjenega UV predpomnilnika, zato je vsaka projekcija izračunana enkrat in deljena med različicami. Pri meritvi so kalibracija in maske že v RAM; branje/dekodiranje datotek, priprava, risanje in CSV zapis so izključeni. Po kamerah je merjena tudi razlika `image_minus_scan_s`. Čas RGB-D vrstice meri samo fallback, ne registracije globine, ki ni na voljo. Prištete čase združevanja vrsticam ni treba šteti dvakrat. Časov tega CPU testa ne seštevamo s percentili prejšnje GPU meritve v nov percentil celotnega sistema.

## Primeri

Modro: ohranjeni projicirani zadetki; rdeče: odstranjeni. Rumeno so native okvirji. V vsakem primeru so tri različice istega sprednjega pogleda; številke v glavni tabeli so združene čez **vse tri kamere**. Vzorci 0, 4 in 9 so izbrani vnaprej. Pri srednjem primeru je vidno pohištvo s steno v ozadju; brez RGB-D ali ročnih oznak ne trdimo, da vemo, kateri zadetki so prava stena in kateri predmet. Primer prikazuje razliko odločitev, ne potrjene ohranitve stene.

![Vzorec 0](examples/sample-00-front.png)
![Vzorec 4: predmet in vidna stena v ozadju](examples/sample-04-front.png)
![Vzorec 9](examples/sample-09-front.png)

[Protokol s hashi mask in drugih vhodov](protocol.json) · [Preverjanje](validation.json) · [Povzetek JSON](summary.json) · [Koda](check_lidar.py). Vse maske so preverjene glede števila, dimenzij in površine v shranjenih rezultatih ter popisane s SHA256.

**Sklep:** primerjava pokaže razlike v izločanju po okvirju in maski na teh desetih skenih. RGB-D del ostane nepreizkušen zaradi manjkajočih podatkov; izveden in preverjen je le varni fallback. To je **preizkus filtriranja, brez ocene izboljšanja lokalizacije**. [Časi izvajanja Florence‑2 in SAM 2](../00_florence_sam_timing/SUMMARY_SL.md) so objavljeni v ločenem povzetku.

Izvedba: `OPENBLAS_NUM_THREADS=1 python3 results/21.11.26/00b_lidar_mask_check/check_lidar.py`. Zaključenega merjenega prehoda ne ponavlja. Vhodne slike in maske ostanejo v lokalnih mapah časovnega testa.
