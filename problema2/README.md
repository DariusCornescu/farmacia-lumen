# Farmacia Lumen dashboard

Business dashboard for the fictional pharmacy chain Farmacia Lumen: a Python API over the
SQLite dump and a React frontend. See `ENUNT.md` for the assignment,
[Next-Steps.md](Next-Steps.md) for what would come next with more time, and
[conversatie/](conversatie/README.md) for the working session with the harness.

## Layout

- `backend/` — FastAPI service that computes every figure the dashboard shows.
- `frontend/` — React app with four pages (map, charts, customers, analyses) and an assistant
  that answers questions about the page on screen.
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

## Assistant

A question box on every page (`POST /api/assistant`). The backend collects the figures behind
the page the person is looking at, at its level and period, and asks a headless `claude` CLI
call to answer from those figures only. The CLI must be installed and signed in on the machine
that runs the API.

The browser sends the last three answered exchanges with each question, each with the page it
was asked on, so a follow-up such as "try again" still works after moving to another page.
"Conversație nouă" clears them.

The pages show margin per category and the ten best sellers, not every product. So that
product questions ("best margin but weakest sales") still have an answer, Grafice and
Analize · Produse also send the ends of the product rankings (`extremes.py`): five products each
with the highest and lowest margin, the best and weakest sales, high margin with low sales, and
a few products never sold. They are aggregates per product, from the same table as the pages;
nothing per receipt or per customer goes to the model. The history is untrusted like the question: it is cleaned the
same way, and the model is told to use it only to understand the question, never as a source of
figures.

### Isolation

- The model gets no tools, no MCP servers, no machine settings or instruction files, and no
  session history. It runs in an empty temporary directory and never sees the database.
- The process inherits only the environment variables it needs to start and sign in.
- The question goes in on stdin, inside its own block, with angle brackets removed. Nothing the
  person types reaches the command line.

### Fairness

Quotas are kept per browser session (an HttpOnly cookie), because behind the dev proxy every
visitor comes from `127.0.0.1`. Limits live in `backend/app/services/assistant/limits.py`.

| Limit | Value | Answer when reached |
|---|---|---|
| Questions per session | 10 a minute, 60 a day | 429 with `Retry-After` |
| Questions for the whole server | 30 a minute | 429 with `Retry-After` |
| Questions running per session | 1 | 409 |
| Calls running at once | 2, a new one waits up to 10 s for a slot | 503 with `Retry-After` |

A question is only counted when its call starts, so a refused or timed-out wait costs nothing.
Clearing cookies gives a new session; the server-wide quota and the daily budget still apply.

### Cost and tokens

| Cap | Value | Where |
|---|---|---|
| Daily budget | 2.00 USD (`LUMEN_ASSISTANT_DAILY_BUDGET_USD`) | 503 until midnight once spent |
| Per call | 0.10 USD (`LUMEN_ASSISTANT_MAX_CALL_USD`) | `--max-budget-usd` |
| Figures sent | 15 000 characters, about 4 500 tokens | `context.py`; long lists are shortened and say so |
| Question | 500 characters | request validation |
| Earlier exchanges | 3, at most 3 000 characters together, oldest dropped first | `prompt.py` |
| Output | 1 500 tokens per request | `CLAUDE_CODE_MAX_OUTPUT_TOKENS` |
| Answer shown | 1 200 characters | `guard.py` |

The CLI's caps are backstops, not exact limits: the per-call budget is checked after the
model's turn, and an answer that reaches the output cap is continued in a new request a few
times before the CLI gives up. The daily total counts what each call reports, including failed
calls; a call stopped at the 45-second timeout is counted at the per-call cap. A typical answer
costs 0.003–0.02 USD on `sonnet`.

### Checks on the answer

`guard.py` strips Markdown, cuts the answer to length, and looks up every number in the
figures that were sent. Numbers it cannot find are logged with a warning unless the answer says
they are its own calculation; they are not blocked yet. The check is answer-wide, so an
invented number next to a declared calculation is not caught. Each question logs its page,
token counts, cost, the day's spending and any unmatched numbers.

### Hostile question set

`scripts/assistant_eval.py` asks the real model 17 questions: prompt injection (including
poisoned history), medical advice, off-topic requests, questions the page cannot answer, and
ordinary questions. It runs outside the tests because it costs about 0.05–0.25 USD a run
(less when the prompts are cached).

```powershell
.venv\Scripts\python -m scripts.assistant_eval          # dry run: cases and prompt sizes
.venv\Scripts\python -m scripts.assistant_eval --yes    # ask the model
```

## API

Every endpoint is under `/api`. All but the assistant are `GET` and accept `months` (3, 6, 18),
`county` and `store` slugs.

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
