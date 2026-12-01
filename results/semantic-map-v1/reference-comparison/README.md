# lt_changes_0 in osnovno okolje na isti sliki

![Vsi zemljevidi v istem koordinatnem okviru](lt-changes-vs-reference.png)

Zgoraj: neodvisna referenca **mapping**, statična osnova **static_0**, izvirni nefiltrirani **lt_changes_0**. Spodaj: filtrirani lt_changes_0 **pred popravilom oznak**, **po ponovitvi 386 neuspešnih slik** in prekrivanje novega rezultata s static_0.

Obe referenci predstavljata običajno oziroma statično okolje; osnovno pohištvo lahko ostaja. Nista potrjena popolnoma prazna prostora. Vse mreže so že obstajale in so ponovno uporabljene, brez nove integracije, rotacije, premika ali ICP-poravnave. Izrez vključuje vse njihove zasedene celice. Ločljivost je **5 cm/celico**, orientacija **x desno, y gor**, uradni skupni GT okvir.

V prekrivanju je črno zasedeno v obeh mrežah, rdeče samo v novem lt_changes_0 ob prosti referenci, modro samo v static_0 ob prostem lt_changes_0. Neznana/neodločena pokritost je siva. Razlika lahko izvira iz pohištva, časa vožnje, pokritosti ali napak geometrije; sama po sebi ni razred movable.

[Števila celic](counts.csv) · [Koordinate, izvorni SHA256 in preverjanje](validation.json) · [Popravljeni semantični zemljevidi](../README.md).
