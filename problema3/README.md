# Problema 3: Farmacia Lumen restocking simulator

A day-by-day simulator of the depot-to-pharmacy supply network, used to compare restocking
policies and routing algorithms on the same data. See `ENUNT.md` for the problem statement.

Python 3.12, standard library only.

## Run

From this folder:

```powershell
python prepare_db.py
python verify_baseline.py
python compare_policies.py
python ablation.py
python benchmark_routers.py
python -m unittest discover -s tests -t .
```

- `prepare_db.py` extracts the SQL dump and builds `data/problema3.db`. The `data/` folder is
  gitignored.
- `verify_baseline.py` runs the baseline formula from `ENUNT.md` and compares the result with
  every log table in the database. It exits with code 1 if any row differs.
- `compare_policies.py` runs the baseline and the need-based policy on the same days and prints
  them side by side. It exits with code 1 if the new policy is worse than the baseline on
  out-of-stock episodes, km or expired units. The new policy is run without a route-length
  limit and with each limit passed in `--max-route-km` (default: 1300 and 1050 km).

- `ablation.py` breaks the gain into its parts: it adds one part at a time to the baseline,
  removes one part at a time from the need-based policy, and limits the fleet to 2 and 1 trucks.
  It takes several minutes.
- `benchmark_routers.py` records the daily routing problems of the need-based policy and solves
  the same problems with every router: km, distance from the optimum and time.

## What a simulated day does

1. Scrap lots whose expiry date has passed (depot and pharmacies).
2. Receive supplier lots at the depot.
3. Ask the restocking policy for today's orders.
4. Pick lots at the depot and ship what is available.
5. Ask the router for the truck routes and count the km.
6. Sell from the shelves, earliest expiry first.
7. Count pharmacies and products that close the day with an empty shelf.

## Reported metrics

Out-of-stock episodes, km driven, expired units (depot and pharmacies separately) and lost
sales in units.

Demand is the logged sales, which were already capped by the baseline's stock. Lost sales are
therefore 0 for the baseline and a lower bound for any other policy.

## Swapping algorithms

| Seam | Interface | Baseline implementation |
|---|---|---|
| What to send where | `lumen.policies.base.RestockPolicy` | `lumen.policies.baseline.BaselinePolicy` |
| Truck routes | `lumen.routing.base.Router` | `lumen.routing.direct.DirectRouter` |
| Which lots go to which store | `lumen.picking.Allocator` | `LotOrderAllocator(first_in_first_out)` |
| Customer demand | `lumen.scenario.DemandSource` | `lumen.scenario.RecordedSalesDemand` |

A policy only sees a `NetworkView`: current stock, past sales and the promotion calendar. Future
demand is not reachable from it. The simulator computes km itself from the stops a router
returns and rejects routes that overload a truck, drop a load or exceed the maximum route
length (`Simulator(max_route_km=...)`, unlimited by default).

`Simulator(max_trucks=...)` limits the fleet, one route per truck per day. When the orders do not
fit, the simulator ships the most urgent ones (the policy lists them first) and leaves the rest
for another day.

Routers: `DirectRouter`, `NearestNeighbourRouter`, `SavingsRouter` (Clarke & Wright, optional
local search), `GeneticRouter` (optional local search), `AcoRouter` and `ExactRouter`.

## The need-based policy

- `lumen.forecast.DemandEstimator`: exponential moving average of daily sales per store and
  product. Days that closed with an empty shelf are skipped, so a stock-out cannot drag the
  estimate to zero. Promotion dates come from the calendar and each promotion's uplift is
  learned from its own sales (`compare_policies.py --no-promotions` turns this off).
- `lumen.policies.need_based.NeedBasedPolicy`: visits a store when the out-of-stock episodes
  expected today pass a threshold that grows with the distance from the depot. Stores close to a
  truck that is already going out join it if they would need a visit within a few days. Far
  stores get more days of cover per delivery.
- `lumen.allocation.NeedBasedAllocator`: the lot closest to expiry leaves first and only goes
  where the store sells it in time. When the depot is short, the store with the fewest days of
  cover is served first.
- `lumen.routing.aco.AcoRouter`: ant colony routing with a savings heuristic, pheromone limits, a
  fixed seed and a final 2-opt pass. `lumen.routing.exact.ExactRouter` gives the optimum for up
  to 10 stores and is used as the reference.

All tunable numbers live in `NeedBasedSettings`, `SellThroughRule` and `AcoSettings`.
