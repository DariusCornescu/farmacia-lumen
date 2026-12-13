# Problema 3: simulator de reaprovizionare pentru Farmacia Lumen

Simulator zi cu zi al rețelei depozit–farmacii, folosit pentru a compara politici de
reaprovizionare și algoritmi de rutare pe aceleași date. Enunțul este în `ENUNT.md`.

Python 3.12, doar biblioteca standard.

## Metoda propusă

### Cum am privit problema

Aprovizionarea farmaciilor este o problemă de rutare a vehiculelor cu capacitate (CVRP) legată de
o problemă de stocuri. Există un depozit (Chitila), 19 farmacii, 66 de produse și un camion de
1.200 de unități, iar în fiecare zi trebuie decis ce primește fiecare farmacie și pe ce traseu.

Formula de bază are trei slăbiciuni:

- vizitează fiecare farmacie la 3 zile, indiferent dacă are nevoie sau nu;
- trimite o cursă separată depozit → farmacie → depozit pentru fiecare farmacie;
- când depozitul nu are destulă marfă, servește întâi farmaciile cu id mic, nu pe cele care au
  cea mai mare nevoie, și dă loturile în ordinea intrării în depozit (FIFO), nu după expirare.

Cele trei metrici nu se pot optimiza perfect în același timp. Mai multe livrări scad
episoadele fără stoc, dar cresc kilometrii; stocuri mai mari pe raft scad lipsurile, dar cresc
produsele expirate. Metoda caută un compromis, cu o condiție minimă: politica nouă nu are voie să
iasă mai slabă decât baseline-ul la niciuna dintre cele trei metrici.

### Ideile metodei

1. **Stocul se distribuie după nevoie, nu după id.** Pentru fiecare farmacie și produs se
   estimează cât se vinde pe zi și câte zile mai ajunge stocul. Când depozitul nu are destul,
   este servită întâi farmacia cu cele mai puține zile de acoperire.
2. **Cererea se estimează pe farmacie, nu pe zonă.** Estimarea este o medie mobilă exponențială
   a vânzărilor din fiecare farmacie. Zilele în care raftul a fost gol sunt sărite, pentru că
   atunci vânzarea zero nu înseamnă că nu există cerere. Promoțiile din calendar sunt luate în
   calcul.
3. **Nu batem drumul pentru puțin.** O farmacie este vizitată doar când riscul de a rămâne fără
   stoc depășește un prag, iar pragul crește cu distanța față de depozit. Farmaciile îndepărtate
   sunt vizitate mai rar, dar primesc mai multe zile de stoc la o livrare.
4. **Farmaciile apropiate urcă în același camion.** Când un camion pleacă oricum, farmaciile de
   lângă traseul lui care ar avea nevoie de o vizită în următoarele zile sunt aprovizionate
   acum, dacă ocolul este mic.
5. **Medicamentele cu expirare mai îndepărtată ajung în zonele vizitate rar.** La depozit,
   lotul care expiră primul pleacă primul (FEFO), dar numai spre o farmacie care îl vinde până
   la expirare, după viteza de vânzare a acelei farmacii. Astfel, farmaciile rar vizitate sau
   cu vânzări mici primesc loturi cu termen mai lung.
6. **Traseele se construiesc cu o colonie de furnici (ACO).** Fiecare furnică alege următoarea
   farmacie după probabilitatea p ∝ τ^α · η^β, unde τ este feromonul depus de traseele bune, iar
   η este economia de drum obținută când două farmacii sunt legate în aceeași cursă (euristica
   Clarke & Wright). Parametrii sunt α = 1, β = 2, 10 furnici, 50 de iterații, evaporare 0,1 și
   limite pentru feromon. La final, fiecare traseu este îmbunătățit cu 2-opt. Seed-ul este fix,
   deci rezultatele se pot reproduce, iar un algoritm exact servește ca referință pe zilele mici.

### Rezultate

Pe cele 301 zile din baza de date, fără promoții:

| | Baseline | Metoda propusă, fără limită | Limită 1.300 km/traseu | Limită 1.050 km/traseu |
|---|---|---|---|---|
| Episoade fără stoc | 70.994 | 3.316 | 3.231 | 3.609 |
| Km parcurși | 921.800 | 267.048 | 270.545 | 311.565 |
| Unități expirate | 10.584 | 777 | 773 | 753 |
| Curse | 1.900 | 461 | 472 | 521 |

Metoda nu este mai slabă decât baseline-ul la nicio metrică, în niciuna dintre variante.
Ablațiile (`ablation.py`) arată că cea mai mare parte din câștig vine din vizitele după nevoie,
din gruparea farmaciilor în același camion și din FEFO. Rutarea ACO contribuie mai puțin:
Clarke & Wright cu căutare locală dă trasee aproape la fel de scurte, de circa 100 de ori mai
repede (`benchmark_routers.py`).

### Limitări

- Cererea este luată din vânzările înregistrate, plafonate de stocul baseline-ului.
- Parametrii au fost reglați pe aceleași 301 de zile pe care au fost evaluați.
- Livrarea se face în aceeași zi în care se comandă, ceea ce este optimist pentru traseele lungi.
  Ce aș face mai departe este descris în [Next-Steps.md](Next-Steps.md).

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
  afișează una lângă alta (implicit fără promoții, ca în tabelul de mai sus; `--promotions`
  activează calendarul de promoții, iar `--router savings` folosește Clarke & Wright cu căutare
  locală în loc de ACO). Se oprește cu codul 1 dacă politica nouă este mai slabă decât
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
  promoții este învățată din vânzările ei (`compare_policies.py --promotions` activează asta).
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
