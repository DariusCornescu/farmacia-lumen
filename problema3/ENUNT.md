# Problema 3 — Aprovizionarea farmaciilor „Farmacia Lumen”

## Task

- Folosiți **claude code / codex / pi / alt harness** pentru a găsi un algoritm de aprovizionare mai bun.
- Pe următoarele metrici:
    - **episoade out of stoc** (zi × produs per farmacie fără stoc);
    - **kilometri parcurși** în timpul distribuției;
    - **produse expirate** mai puține.

## Fișiere

- `problema3_database.sql.tar.gz`: baza de date, ca dump SQL (SQLite).

## Formula de bază (cea care a generat datele)

    ZI_INDEX = numărul de zile de la 2025-07-04 (2025-07-04 are ZI_INDEX 0)
    în fiecare zi, după casarea de dimineață și recepția de la furnizori:
        pentru fiecare farmacie m (id 1..19), în ordinea id-urilor:
            dacă (ZI_INDEX + m) mod 3 != 0: sari peste       # fiecare farmacie are livrare o dată la 3 zile
            livrare = {}
            pentru fiecare produs p:
                media = (vânzările lui p la m ieri și în cele 6 zile dinainte) / 7
                        # în primele 6 zile de rodaj: împărțit la câte zile de istoric există
                stoc  = stocul lui p la m acum (după casarea de dimineață, înainte de livrare)
                dacă stoc < media × 3:
                    livrare[p] = ceil(media × 6 − stoc)       # completează până la media × 6
            dacă livrare nu e goală:
                o cursă SEPARATĂ: depozit → m → depozit       # km = 2 × distanța depozit–farmacie
                depozitul dă marfa FIFO (lotul intrat primul în depozit pleacă primul),
                cât are; când nu ajunge, farmaciile cu id mic sunt servite primele

## Pentru ambele probleme

- Livrați soft-ul / formula, conversația cu claude code / codex / pi / alt harness și câteva rânduri cu ce altceva ați fi făcut dacă aveați mai multe token-uri sau timp la dispoziție.
- Puteți lucra cât doriți.
