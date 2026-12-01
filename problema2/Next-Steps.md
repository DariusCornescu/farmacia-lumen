# Ce aș mai fi făcut cu mai mult timp

**Citește pagina online:** https://claude.ai/artifact/9ETsWug2bZgtU8rNnV8prU

Dashboardul acoperă bine întrebările „ce s-a vândut, unde și cât față de target”: patru pagini, trei niveluri (rețea, județ, farmacie), trei perioade, și un asistent care răspunde din cifrele paginii deschise. Ce lipsește este partea de „ce trebuie făcut”: dashboardul descrie afacerea, dar încă nu arată singur problemele și nici nu le pune un preț. Acolo aș fi continuat, pe trei direcții.

## 1. Un asistent cu unelte fixe, printr-un server MCP

Acum asistentul primește cifrele paginii deschise, plus capetele clasamentelor pe produs. Asta îl ține sigur și ieftin, dar îl și limitează: o întrebare la care pagina nu are răspuns primește doar trimiterea spre altă pagină.

Pasul următor ar fi un server MCP mic, cu câteva funcții read-only scrise de noi, pe care modelul le poate apela când are nevoie de o cifră:

- `clasament_produse(metrica, ordine, limita)`: venit, unități, profit sau marjă pe produs;
- `kpi(nivel)`: venit, profit, bonuri și target pentru rețea, un județ sau o farmacie;
- `serie_lunara(metrica)`: evoluția lunară a unei metrici;
- `stoc_produs(produs)`: stocul și zilele de acoperire ale unui produs, pe farmacii.

Modelul nu ar scrie niciodată SQL. Fiecare funcție e o interogare fixă pe tabelele agregate, iar serverul aplică regulile, nu modelul:

- nivelul și perioada vin din adresa paginii și nu pot fi schimbate de model;
- argumentele sunt din liste închise (metrici, ordini, limite);
- cel mult 20 de rânduri pe rezultat;
- nicio funcție la nivel de bon sau de client; segmentele de clienți apar doar pentru grupe de cel puțin 10 persoane;
- fiecare apel de unealtă se scrie în log, cu argumentele lui.

CLI-ul ar primi doar acest server (`--mcp-config`, `--strict-mcp-config`, `--allowedTools`), iar uneltele lui built-in ar rămâne închise. Costul e real: fiecare apel de unealtă înseamnă încă un tur de model, deci un răspuns ar costa de 2–4 ori mai mult și ar dura mai mult. Versiunea de CLI folosită nu poate limita numărul de tururi, așa că plafonul pe apel și timeout-ul ar trebui strânse, iar setul de întrebări ostile ar trebui extins cu încercări de a enumera datele prin multe apeluri.

## 2. Analize BI care dau concluzii, nu doar grafice

**O pagină „Atenție” ca pagină de start.** O listă ordonată după impactul în lei, pentru nivelul ales:

- farmaciile sub target și cât lipsește;
- produsele lipsă, cu vânzările pierdute estimate din ritmul lor obișnuit;
- stocul în exces, ca valoare imobilizată;
- produsele vândute în pierdere și campaniile care au scăzut profitul;
- farmaciile cu rata de retur neobișnuit de mare.

Fiecare rând ar duce direct la pagina unde se vede detaliul.

**Probleme din date pe care nu le arată încă nimic.** În analiza bazei de date au ieșit:

- 2.009 linii de retur, în valoare de −144.696 lei;
- 4.319 linii vândute în pierdere (−18.476 lei);
- aproximativ 788.800 lei reduceri în `vanzari.reducere`.

Fiecare merită o secțiune: unde apar, la ce produse și în ce campanii.

**„Când”, nu doar lunar.** Bonurile au oră, dar dashboardul arată doar luni. O hartă zi a săptămânii × oră pe farmacie ar ajuta la programul personalului, iar o serie zilnică ar arăta efectul exact al unei campanii sau al unei sărbători.

**Dimensiuni nefolosite.** Regiunile (`regiuni`), brandurile (43), sexul clienților și efectul modificărilor de preț asupra volumului (`preturi`) nu apar nicăieri.

**Anomalii, nu doar praguri.** O farmacie care vinde cu 20% sub sezonul ei obișnuit spune mai mult decât una sub target. Aș fi comparat fiecare lună cu așteptarea pe sezon și aș fi semnalat abaterile mari.

**Clienți: retenție pe cohorte.** Din membrii înscriși într-o lună, câți mai cumpără după 3, 6 și 12 luni, pe județ și pe grupă de vârstă.

## 3. Un design UI/UX mai bun

- **Pornire din probleme.** Pagina „Atenție” ca pagină de start, iar graficele ca pas doi, pentru cine vrea detaliul.
- **Fiecare cifră duce mai departe.** Click pe o farmacie, un produs sau o campanie deschide pagina ei, cu nivelul și perioada păstrate.
- **Asistentul în context.** Un buton „Întreabă despre asta” pe fiecare card, care deschide asistentul cu întrebarea pregătită, și un panou de asistent gândit și pentru telefon.
- **Accesibilitate.** Graficele au acum doar o etichetă pentru cititoarele de ecran. Ar avea nevoie de un tabel cu valorile, de navigare din tastatură prin puncte și de verificare cu un cititor de ecran real.
- **Stări de încărcare și erori mai clare.** Schelete în loc de spinner, iar când baza de date lipsește, un mesaj care spune asta, nu „verifică dacă serverul rulează”.
- **Viteză.** Tabelele agregate nu se schimbă, deci rezultatele pot fi ținute în memorie; acum pagina de grafice reface aceleași calcule la fiecare filtru.
- **Testat cu oameni.** Câteva sesiuni cu managerii care ar folosi dashboardul, pe sarcini concrete („găsește farmacia care are cea mai mare problemă luna asta”), ar arăta ce lipsește mai bine decât orice listă de idei.
