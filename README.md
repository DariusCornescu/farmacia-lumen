# Farmacia Lumen

Two-part retail analytics and operations optimization suite built for the fictional Romanian pharmacy chain **Farmacia Lumen** (21 pharmacies, synthetic SQLite datasets).

## Projects

### 1. Business Dashboard & Guardrailed Headless Assistant ([`problema2/`](problema2/README.md))

- **Backend (FastAPI + SQLite, zero ORM/pandas overhead):** 4-layer architecture (`api` → `services` → `domain` / `repositories`) over 14 precomputed aggregate tables, including day-by-day stock history reconstruction reconciled to the exact unit across all 3,600 store–product pairs.
- **Frontend (React 19 + TypeScript + Vite):** Only 5 runtime dependencies (`react`, `react-dom`, `react-router-dom`, `@tanstack/react-query`, `d3-geo`). Four URL-driven views — **Hartă** (custom Romania choropleth with București/Ilfov callouts, coastal land-snapping, and cluster spreading), **Grafice**, **Clienți**, and **Analize** (6 sections: Stock, Promotions, Seasonality, Basket, Products, Stores) — rendered with custom responsive SVG charts.
- **Headless Claude Assistant:** Isolated zero-tool CLI runner (`--tools ""`, `--strict-mcp-config`, empty temp working directory, env allowlist, process-tree timeout cleanup), HMAC-signed session cookies, rate limiting & daily USD spend caps, active page-filter awareness, numeric grounding guardrails, and a 17-case hostile evaluation script (`scripts/assistant_eval.py`).
- **Docs & process:** [`problema2/README.md`](problema2/README.md) · [`problema2/Next-Steps.md`](problema2/Next-Steps.md) · [`problema2/conversatie/`](problema2/conversatie/README.md)

### 2. Pharmacy Replenishment & Routing Optimizer ([`problema3/`](problema3/README.md))

- **Stdlib-only Python 3.12 simulator:** Reproduces every single row across all 6 historical baseline log tables (640,394 rows verified by `verify_baseline.py`) before evaluating any candidate policy.
- **Need-based policy + FEFO allocation + CVRP routing:** EMA demand forecasting with empty-shelf censoring protection and order-independent online promotion learning, FEFO shelf-room & sell-through lot allocation, distance-aware visit triggers with nearby store joining, and six swappable routers (Direct, Nearest Neighbour, Clarke & Wright savings + local search, Memetic Genetic, Ant Colony Optimization + 2-opt, and an Exact Held-Karp + set-partitioning reference solver).
- **Results over 301 days (<= 1,300 km/route limit, no promotions):**
  - Out-of-stock episodes: **70,994 → 3,231** (−95.4%)
  - Km driven: **921,800 → 270,545** (−70.7%)
  - Expired units: **10,584 → 773** (−92.7%)
- **Docs & process:** [`problema3/README.md`](problema3/README.md) · [`problema3/Next-Steps.md`](problema3/Next-Steps.md) · [`problema3/conversatie/`](problema3/conversatie/README.md)

## Quick Verification

```powershell
# Problema 2 — Backend
cd problema2/backend
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m scripts.build_db
.venv\Scripts\python -m pytest
.venv\Scripts\python -m ruff check .

# Problema 2 — Frontend
cd ../frontend
npm ci
npm test
npm run lint
npm run build

# Problema 3 — Simulator & Optimizer
cd ../../problema3
python prepare_db.py
python verify_baseline.py
python -m unittest discover -s tests -t .
python compare_policies.py
```
