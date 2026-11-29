# Farmacia Lumen dashboard

Business dashboard for the fictional pharmacy chain Farmacia Lumen: a Python API over the
SQLite dump and a React frontend. See `ENUNT.md` for the assignment.

## Layout

- `backend/` — FastAPI service that computes every figure the dashboard shows.
- `frontend/` — React app with three pages: map, charts and customers.
- `data/` — local SQLite database, built from `problema2_database.sql.tar.gz`. Never committed.

## Backend

Requires Python 3.12+. Commands are PowerShell, run from `problema2/backend`.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
```

Build the database (extracts the dump, adds indexes and aggregate tables, rebuilds the stock
history day by day; safe to re-run):

```powershell
.venv\Scripts\python -m scripts.build_db
```

Run the API on http://127.0.0.1:8000 (interactive docs at `/docs`):

```powershell
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Run the tests and the linter:

```powershell
.venv\Scripts\python -m pytest
.venv\Scripts\python -m ruff check .
```

## Frontend

Requires Node 20+. Commands are PowerShell, run from `problema2/frontend`. Start the API first.

```powershell
npm install
npm run dev
```

The app opens on http://localhost:5173 and forwards `/api` to the API on port 8000.

```powershell
npm test
npm run lint
npm run build
```

Every page and level has its own address, and the period is kept in the query string:

| Address | Shows |
|---|---|
| `/harta`, `/harta/judet/cluj`, `/harta/farmacie/cluj-marasti` | map page for the country, a county, a store |
| `/grafice`, `/grafice/judet/cluj`, `/grafice/farmacie/cluj-marasti` | charts page at the same three levels |
| `/clienti`, `/clienti/judet/cluj` | customers page for the network or a county |
| `?luni=3`, `?luni=6`, `?luni=18` | the period, on any address |

### Map data

`frontend/src/assets/romania-counties.json` holds the county outlines. It is derived from
Natural Earth 1:10m "Admin 1 - States, Provinces" (public domain). To regenerate it, download
`ne_10m_admin_1_states_provinces.geojson` from the Natural Earth repository and run, from
`problema2/backend`:

```powershell
.venv\Scripts\python -m scripts.prepare_counties <path-to-the-downloaded-geojson>
```

The map measure is kept in the query string as `?masura=venit`, `profit` or `target`, and the
category filter of the charts page as `?categorie=<slug>`.

## Data rules

Implemented in `backend/app/domain/` and covered by tests:

- Revenue, profit and units are net: returns reduce the totals.
- Birth years 1900 and 2008 mean "age unknown".
- The offer "TEST - nu folosi" is excluded.
- Target attainment only counts store-months that have a target.
- Periods are the last 3, 6 or 18 months of data. 3 and 6 months are compared with the same
  months one year earlier; 18 months have no comparison.
- Comparisons are like-for-like: a store-month counts only if the store was open in that month
  and in the same month a year earlier. This handles Deva (closed 2026-06-30) and Cluj Mărăști
  (opened 2026-03-16).

## API

All endpoints are `GET` under `/api` and accept `months` (3, 6, 18), `county` and `store` slugs.

| Endpoint | Returns |
|---|---|
| `/meta` | data range, the three periods, counties, stores, categories |
| `/map?measure=` | county values with color steps, store points with sparklines |
| `/summary?measure=` | the four KPIs plus the country, county or store detail block |
| `/charts/revenue-monthly`, `margin-monthly`, `receipts-monthly`, `basket-monthly`, `units-monthly` | one point per month of the period |
| `/charts/categories?metric=` | revenue or units per category (subcategories when `category` is set) |
| `/charts/target-attainment` | attainment per store, or per month for a single store |
| `/charts/top-products?metric=&limit=` | best-selling products |
| `/customers/summary`, `age-groups`, `age-category-mix`, `age-by-county` | loyalty members by age |
| `/customers/inactive`, `card-split`, `enrollments` | members inactive for 90 days, receipts with and without a card, new members per month |
| `/analyses/stock/stores` | stock status counts, median days of cover and days out of stock per store |
| `/analyses/stock/products?status=&page=` | every product in stock, most urgent first, 25 per page |
| `/analyses/stores` | monthly revenue per m² and per employee, network ranks and medians |
| `/analyses/products` | products per price band and category, profit and monthly margin per category |
| `/analyses/basket` | single-item receipts per subcategory; product pairs bought together (whole network) |
| `/analyses/season` | revenue per category per month; sales around holidays and school start against ordinary weeks |
| `/analyses/promotions` | per campaign: units, revenue, profit and margin of its products against the four weeks before |

Chart endpoints also accept a main `category` slug.
