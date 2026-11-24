# Problema 3: simulator de reaprovizionare pentru Farmacia Lumen

Simulator zi cu zi al rețelei depozit–farmacii, folosit pentru a compara politici de
reaprovizionare și algoritmi de rutare pe aceleași date. Enunțul este în `ENUNT.md`.

Python 3.12, doar biblioteca standard.

## Rulare

Din acest folder:

```powershell
python prepare_db.py
python verify_baseline.py
python compare_policies.py
python ablation.py
python benchmark_routers.py
python -m unittest discover -s tests -t .
```

- `prepare_db.py` extrage dump-ul SQL și construiește `data/problema3.db`. Folderul `data/`
  este ignorat de git.
- `verify_baseline.py` rulează formula baseline din `ENUNT.md` și compară rezultatul cu fiecare
  tabel de jurnal din baza de date. Se oprește cu codul 1 dacă vreun rând diferă.
- `compare_policies.py` rulează baseline-ul și politica bazată pe nevoie pe aceleași zile și le
  afișează una lângă alta. Se oprește cu codul 1 dacă politica nouă este mai slabă decât
  baseline-ul la episoade fără stoc, km sau produse expirate. Politica nouă rulează fără limită
  de lungime a traseului și cu fiecare limită din `--max-route-km` (implicit: 1300 și 1050 km).
- `ablation.py` descompune câștigul pe părți: adaugă o parte pe rând la baseline, scoate o parte
  pe rând din politica bazată pe nevoie și limitează flota la 2 și la 1 camioane. Durează
  câteva minute.
- `benchmark_routers.py` înregistrează problemele zilnice de rutare ale politicii bazate pe
  nevoie și le rezolvă cu fiecare router: km, distanța față de optim și timp.

## Ce face o zi simulată

1. Scoate din stoc loturile cu data de expirare depășită (depozit și farmacii).
2. Primește loturile de la furnizor în depozit.
3. Cere politicii de reaprovizionare comenzile de azi.
4. Alege loturile din depozit și expediază ce este disponibil.
5. Cere routerului traseele camioanelor și numără km.
6. Vinde de pe raft, întâi loturile cu expirarea cea mai apropiată.
7. Numără farmaciile și produsele care închid ziua cu raftul gol.

## Metrici raportate

Episoade fără stoc, km parcurși, unități expirate (separat pentru depozit și farmacii) și
vânzări pierdute în unități.

Cererea este cea din vânzările înregistrate, care erau deja plafonate de stocul baseline-ului.
De aceea vânzările pierdute sunt 0 pentru baseline și reprezintă o limită inferioară pentru
orice altă politică.

## Înlocuirea algoritmilor

| Punct de extensie | Interfață | Implementarea baseline |
|---|---|---|
| Ce se trimite unde | `lumen.policies.base.RestockPolicy` | `lumen.policies.baseline.BaselinePolicy` |
| Traseele camioanelor | `lumen.routing.base.Router` | `lumen.routing.direct.DirectRouter` |
| Ce loturi ajung la ce magazin | `lumen.picking.Allocator` | `LotOrderAllocator(first_in_first_out)` |
| Cererea clienților | `lumen.scenario.DemandSource` | `lumen.scenario.RecordedSalesDemand` |

O politică vede doar un `NetworkView`: stocul curent, vânzările trecute și calendarul
promoțiilor. Cererea viitoare nu poate fi accesată de acolo. Simulatorul calculează singur km
din opririle returnate de un router și respinge traseele care supraîncarcă un camion, pierd o
încărcătură sau depășesc lungimea maximă (`Simulator(max_route_km=...)`, implicit fără limită).

`Simulator(max_trucks=...)` limitează flota la un traseu pe camion pe zi. Când comenzile nu
încap, simulatorul expediază pe cele mai urgente (politica le listează primele) și lasă
restul pentru altă zi.

Routere: `DirectRouter`, `NearestNeighbourRouter`, `SavingsRouter` (Clarke & Wright, cu
căutare locală opțională), `GeneticRouter` (cu căutare locală opțională), `AcoRouter` și
`ExactRouter`.

## Politica bazată pe nevoie

- `lumen.forecast.DemandEstimator`: medie mobilă exponențială a vânzărilor zilnice pe magazin
  și produs. Zilele care s-au încheiat cu raftul gol sunt sărite, ca o rupere de stoc să nu
  tragă estimarea spre zero. Datele promoțiilor vin din calendar, iar creșterea fiecărei
  promoții este învățată din vânzările ei (`compare_policies.py --no-promotions` dezactivează
  asta).
- `lumen.policies.need_based.NeedBasedPolicy`: vizitează un magazin când episoadele fără stoc
  așteptate azi depășesc un prag care crește cu distanța față de depozit. Magazinele apropiate
  de un camion care pleacă oricum se alătură lui dacă ar avea nevoie de o vizită în câteva
  zile. Magazinele îndepărtate primesc mai multe zile de acoperire la o livrare.
- `lumen.allocation.NeedBasedAllocator`: lotul cel mai aproape de expirare pleacă primul și
  ajunge doar unde magazinul îl vinde la timp. Când depozitul nu ajunge, este servit întâi
  magazinul cu cele mai puține zile de acoperire.
- `lumen.routing.aco.AcoRouter`: rutare cu colonie de furnici, cu euristică de economii (savings),
  limite de feromon, seed fix și o trecere finală 2-opt. `lumen.routing.exact.ExactRouter` dă
  optimul pentru cel mult 10 magazine și este folosit ca referință.

Toate valorile reglabile se află în `NeedBasedSettings`, `SellThroughRule` și `AcoSettings`.
