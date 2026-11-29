# Ce as mai fi facut cu mai mult timp

Problema Farmaciei Lumen este, în fond, o problema de rutare a vehiculelor cu capacitate (CVRP) legata de o problema de stocuri: in fiecare zi trebuie decis ce primeste fiecare farmacie si pe ce traseu ajunge marfa. Dintre cele trei metrici, kilometrii parcursi erau partea în care formula de baza pierdea cel mai mult, pentru ca trimitea o masina separata la fiecare farmacie. Politica noua a redus kilometrii de la 921.800 la aproximativ 260.000, dar a facut-o într-o lume mai simpla decât cea reala. Acolo as fi continuat.

## O zi de condus în România nu are 1.300 de kilometri

Simulatorul livreaza totul în aceeasi zi: camionul pleaca dimineața din Chitila, trece prin toate farmaciile de pe traseu și se întoarce seara. Am pus o limită de 1.300 km pe traseu, apoi una de 1.050 km, ca sa nu castigam din ceva ce baseline-ul nu face. Dar nici 1.050 km nu sunt o zi realista de lucru.

Un sofer de camion are voie sa conduca cel mult 9 ore pe zi (de două ori pe săptămână 10), cu o pauza de 45 de minute dupa 4 ore și jumatate. Pe drumurile din România, cu portiuni de autostrada, drumuri nationale si traversari de orase, o viteza medie de 60–70 km/h e deja optimista. Asta înseamna cam 550–650 km intr-o zi, iar din timpul asta mai trebuie scazute descarcările la fiecare farmacie. Doar drumul de la București la Cluj are, dupa baza de date, 398 km, iar pe sosea în jur de 450 km, adică 7–8 ore. Un tur Chitila -> Sibiu -> Cluj -> Oradea si înapoi nu încape într-o zi, nici măcar în doua

Primul lucru pe care l-as fi facut este sa construiesc scenarii realiste: o limită de timp de condus în loc de una de kilometri, timp de descarcare la fiecare oprire, viteze diferite pe autostrada și pe drum național, si rute care durează mai multe zile, cu noapte petrecută pe drum. Abia în lumea asta se vede cât de bun este cu adevărat algoritmul.

## Cu câte zile înainte trebuie să comandăm?

Din prima întrebare decurge a doua, iar pe ea o consider cea mai importanta. Daca o farmacie din Cluj observa luni ca ramane fara un medicament, iar camionul este în acel moment în Iasi și nu are marfa în el, comanda nu ajunge luni. Camionul trebuie sa se întoarcă în Chitila, sa încarce și sa traverseze țara. Pot trece trei-patru zile, iar în tot acest timp raftul este gol. Exact acolo apar episoadele de out of stock pe care simulatorul de acum nu le vede, pentru ca la el marfa comandată dimineața ajunge în aceeași zi.

Aș fi introdus deci un **timp de livrare (lead time)** pentru fiecare farmacie, care depinde de:

- distanța față de depozit și de celelalte farmacii de pe traseu;
- unde se află camionul în ziua comenzii și ce are deja încărcat;
- ora limită până la care se mai poate încărca marfa pentru plecarea de a doua zi.

Cu acest timp de livrare, regula de comandă se schimbă. O farmacie nu mai comanda atunci când stocul nu mai ajunge pentru azi, ci atunci când nu mai ajunge **până la următoarea livrare care poate ajunge efectiv la ea**. Pentru o farmacie din București asta poate însemna o zi. Pentru Cluj, Oradea sau Suceava poate însemna patru-cinci zile, iar stocul de siguranța trebuie să crească pe măsură, pentru că o prognoză pe cinci zile este mai nesigură decât una pe o zi. Aș fi vrut sa aflu, din simulare, care este numărul minim de zile de avans pentru fiecare zonă astfel încât OOS-ul să nu crească, și cât costă asta în stoc ținut pe raft și în produse expirate.

## Ce urma după aceea

- **Camionul ca parte din stare.** Algoritmul ar trebui să știe unde este fiecare camion, ce are în el și când se întoarce, și să planifice pe mai multe zile, nu doar pentru ziua de azi.
- **Un depozit regional sau un punct de transfer.** Cu farmacii la Cluj, Oradea, Sibiu și Timișoara, un punct intermediar în centrul țării ar putea scurta mult timpul de livrare pentru vest. Aș fi comparat în simulator varianta cu un singur depozit cu cea cu două.
- **Flota reală.** Baza de date nu spune câte camioane are Lumen. Aș fi rulat scenarii cu 1, 2 și 3 camioane, cu timp de livrare, ca să văd unde se rupe politica.
- **Validare pe zile nevăzute.** Parametrii politicii au fost reglați pe aceleași 301 de zile pe care au fost și evaluați. Aș fi păstrat ultimele două luni deoparte, ca test.
- **Cererea reală, nu doar vânzările.** Vânzările înregistrate sunt plafonate de stocul pe care l-a avut baseline-ul, deci acolo unde raftul a fost gol nu știm cât s-ar fi vândut. Un model de cerere care estimează și vânzările pierdute ar face comparația mai corectă.
