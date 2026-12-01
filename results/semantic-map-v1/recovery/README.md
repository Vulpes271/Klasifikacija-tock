# Zemljevidi po ponovitvi neuspešnih slik

Ponovljenih in tehnično preverjenih je bilo **386** neuspešnih slik (235 kontekstnih preskokov, 147 neveljavnih JSON odgovorov, štiri napake Florence). Vseh **6565 izbranih slik pri 5 Hz** zdaj ima veljavno shranjeno razvrstitev. Prejšnjih **6179 veljavnih odgovorov** je ostalo nespremenjenih. Polni originalni vhodi in isti Qwenov digest so ohranjeni; kontekst je 16384 tokenov, izhod zahteva razred in reason. Štiri Florence napake so bile odpravljene z dekodiranjem num_beams=1; koordinat nismo ročno popravljali.

![Isti izrez, koordinate, orientacija in merilo](before-after-whole.png)

[Ločena števila zadetkov in celic pred/po](class-counts-before-after.csv) · [Meritve majhnih komponent](noise-proxy.csv) · [Numerični pregled](comparison-validation.json).

Izpuščeni movable zadetki: **28996 → 29932**. Zadetki z razlogom missing_mask: 1997214 → 1872501.

Majhne ločene zasedene komponente so približek šuma, ne ground truth. Prekrivanje mask, razredni konflikti in časovne vrzeli med 5 Hz slikami in 15 Hz LiDAR-jem še lahko ohranijo uncertain geometrijo. Vsi kriteriji filtriranja so nespremenjeni.

![Ponovljena front slika pri 1:08,4](reported-frame-68.4.png)

[Sken 1026: vsi ID-ji in razredi pred/po](reported-scan-1026.csv). Barvne fotografske točke kažejo slikovno podporo; končni razred upošteva še druge kamere, celico in podporo skozi čas.

[Obnovljeni celotni zemljevidi](../README.md) · [Numerični sloj celic](../cell-layer.npz). Video je ponovno izdelan z obnovljenimi oznakami in lokalizacijo na obnovljenem zemljevidu; zamenjan je na isti lokalni poti results/semantic-localization-v1/lt_changes_0/driving-three-cameras.mp4. Vseh 6540 prikazanih pogledov kamer ima veljavno razvrstitev. [Dokaz zamenjave](video-refresh-validation.json). Neodvisni vizualni Assay ostaja nedosegljiv in ni štet kot uspešen.

[Sprememba vseh razlogov negotovosti](reason-counts-before-after.csv) · [Pomen bitov reason_bits v CSV](reason-bits.json); razlogi se lahko prekrivajo na istem zadetku.

## Ista tri območja pred in po ponovitvi

### office chair

![Fotografska osnova in isti koordinatni izrez pred/po](zoom-1-before-after.png)

### The box

![Fotografska osnova in isti koordinatni izrez pred/po](zoom-2-before-after.png)

### The wall

![Fotografska osnova in isti koordinatni izrez pred/po](zoom-3-before-after.png)

[Koordinate in števila za vse tri izreze](zoom-areas.csv).

## Preverjena sličica videa pri 1:08,4

![Dejansko dekodirana sličica novega MP4](video-frame-68.4.png)
