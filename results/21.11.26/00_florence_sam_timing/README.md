# Florence-2 grounding → SAM 2: kratek časovni test

Meritev 23. 11. 2026, `static_0`, ROI `[5.0, -10.8, 13.8, -5.0]` m. Deset enakomerno izbranih vzorcev iz časovnega obiska sobe; pri vsakem najbližje slike vseh treh kamer, največ 50 ms razmika med kamerami. Isti front posnetki se uporabijo v obeh načinih, vsakič s svežo inferenco. Izbor je določen pred meritvami, brez izbora po rezultatu.

Znane premične vrste: **chair, table, box**. Za vsako sliko se izvedejo trije ločeni `<CAPTION_TO_PHRASE_GROUNDING>` klici s frazami `a chair`, `a table`, `a box`. Native okvirji se validirajo in obdelajo z obstoječim `filter_regions`; SAM izdela eno masko na regijo. Ni `<OD>`, generiranja opisov ali Qwen klicev. Število predmetov pomeni vrnjene regije, ne neodvisno potrjenih fizičnih predmetov; grounding lahko vrne okvir tudi za odsoten predmet. Test meri čas in ne ocenjuje pravilnosti razredov ali mask.

Modela sta naložena **enkrat**, nato se enkrat ogreje celotni pipeline na drugi, nemerjeni sliki. Najprej deset front vzorcev, nato deset trojčkov. Tri kamere se obdelujejo **zaporedno na enem GPU**, brez paketnega ali vzporednega izvajanja. Znotraj obeh načinov so fresh tudi SAM image embeddingi. Seme 42, Florence FP16/eager, 3 beams, brez vzorčenja; SAM 2.1 Hiera Small FP32 kot obstoječi image pipeline.

Čas teče od že dekodirane RGB slike v RAM do polnoločljivostnih boolean mask v CPU pomnilniku. Grounding vključuje procesor, tri generacije, razčlenitev, validacijo in združevanje regij. SAM vključuje `set_image` in posamične box-predict klice. CUDA je sinhronizirana na mejah. Skupni čas trojčka je posebej merjen čez vse tri slike; ni P95 posamezne slike pomnožen s tri. Branje/dekodiranje datotek, model load, warmup, zapis PNG/CSV in izris niso vključeni. Pri nič okvirjih je vseeno izveden SAM image encoder. P95 je NumPy percentil z linearno interpolacijo; N=10 je majhen opisni vzorec.

| Način | Vzorci / slike | Grounding mediana / P95 [s] | SAM mediana / P95 [s] | Skupaj mediana / P95 [s] | Regije / neprazne maske |
|---|---:|---:|---:|---:|---:|
| front | 10 / 10 | 0.183 / 0.207 | 0.039 / 0.083 | **0.245 / 0.262** | 32 / 32 |
| three | 10 / 30 | 0.554 / 0.575 | 0.147 / 0.190 | **0.700 / 0.750** | 94 / 94 |

GPU: NVIDIA GeForce RTX 5090; torch 2.7.1+cu128; transformers 4.46.0. Skupno nalaganje 2.342 s, en warmup cikel 0.961 s (izključeno iz tabele). Meritve so en zaporedni prehod, brez iskanja nastavitev.

[Posamezne slike in časi](per_image.csv) · [Celotni vzorci in časi trojčkov](per_sample.csv) · [Povzetek CSV](summary.csv) · [Protokol in hashi slik](protocol.json) · [Okolje](environment.json) · [Grounding izhodi in območja mask](detections.json).

Primeri iz istega, vnaprej izbranega vzorca št. 4:

![Front: okvirji in maske](examples/camera_front-masks.jpg)
![Left: okvirji in maske](examples/camera_left-masks.jpg)
![Right: okvirji in maske](examples/camera_right-masks.jpg)

Koda [measure.py](measure.py) uporablja `grounding_common.GROUND`, `freeze`, `draw`, obstoječo Florence konfiguracijo in `gpu_runtime` validacijo ter deljene funkcije `box_segmentation.build_predictor`, `predict_region`, `filter_regions` in `save_preview`. Obstoječi segmentation pipeline uporablja isti deljeni SAM backend. Izvirne slike, lokalni HTTP cache in polnoločljivostne maske ostanejo lokalno, izven commita. Manjkajočih 20 stranskih slik je izluščenih iz istega uradnega `static_0` arhiva; front slike in ZIP indeks so ponovno uporabljeni.

Ponovitev: na novi izhodni lokaciji pripravi isti protokol; za samo obnovo povzetka z obstoječim CSV uporabi `python3 results/21.11.26/00_florence_sam_timing/measure.py --summarize`. GPU izvedba poteka z `--run` v obstoječem `klasifikacija-sam2:local` vsebniku s CUDA in lokalnimi utežmi, brez omrežja. Zaključenih meritev skripta ne ponovi. Spremembe niso uporabljene v lokalizaciji ali gradnji zemljevida.

LILocBench: Trekel et al., IROS 2025, CC BY-NC-SA 4.0.
