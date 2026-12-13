import itertools
import random
import unittest

from lumen.domain import DistanceMatrix, Route, TruckLimits
from lumen.routing.aco import AcoRouter, AcoSettings
from lumen.routing.base import FleetTooSmallError, Router, path_km
from lumen.routing.comparison import RouterWithReference
from lumen.routing.direct import DirectRouter
from lumen.routing.exact import ExactRouter, TooManyStoresError
from lumen.routing.genetic import GeneticRouter, GeneticSettings
from lumen.routing.local_search import improve_routes, two_opt
from lumen.routing.nearest_neighbour import NearestNeighbourRouter
from lumen.routing.savings import SavingsRouter

CAPACITY = 1200
TRUCK = TruckLimits(CAPACITY)


def grid_distances(points: dict[int, tuple[int, int]]) -> DistanceMatrix:
    """Manhattan distances between points; location 0 is the depot."""
    return DistanceMatrix(
        {
            (a, b): abs(points[a][0] - points[b][0]) + abs(points[a][1] - points[b][1])
            for a, b in itertools.permutations(points, 2)
        }
    )


# Two clusters on opposite sides of the depot.
POINTS = {0: (0, 0), 1: (100, 0), 2: (110, 0), 3: (100, 10), 4: (-80, 0), 5: (-90, 5)}
DISTANCES = grid_distances(POINTS)


def total_km(routes: list[Route], distances: DistanceMatrix = DISTANCES) -> int:
    return sum(distances.route_km(route) for route in routes)


def delivered(routes: list[Route]) -> dict[int, int]:
    units: dict[int, int] = {}
    for route in routes:
        for stop in route.stops:
            units[stop.store_id] = units.get(stop.store_id, 0) + stop.units
    return units


class ExactRouterTest(unittest.TestCase):
    def test_one_truck_visits_everything_when_capacity_allows(self) -> None:
        loads = {store: 100 for store in range(1, 6)}
        routes = ExactRouter().route(loads, DISTANCES, TRUCK)
        self.assertEqual(len(routes), 1)
        self.assertEqual(delivered(routes), loads)

    def test_capacity_forces_one_truck_per_cluster(self) -> None:
        loads = {1: 400, 2: 400, 3: 400, 4: 600, 5: 600}
        routes = ExactRouter().route(loads, DISTANCES, TRUCK)
        clusters = sorted(sorted(stop.store_id for stop in route.stops) for route in routes)
        self.assertEqual(clusters, [[1, 2, 3], [4, 5]])

    def test_matches_brute_force_on_a_small_problem(self) -> None:
        loads = {1: 500, 2: 500, 3: 500, 4: 500}
        brute_force = min(
            path_km(order[:split], DISTANCES) + path_km(order[split:], DISTANCES)
            for order in itertools.permutations(loads)
            for split in range(1, 4)
            if len(order[:split]) <= 2 and len(order[split:]) <= 2
        )
        self.assertEqual(total_km(ExactRouter().route(loads, DISTANCES, TRUCK)), brute_force)

    def test_never_worse_than_separate_round_trips(self) -> None:
        loads = {1: 700, 2: 700, 3: 700, 4: 700, 5: 700}
        exact = total_km(ExactRouter().route(loads, DISTANCES, TRUCK))
        direct = total_km(DirectRouter().route(loads, DISTANCES, TRUCK))
        self.assertLessEqual(exact, direct)

    def test_load_above_one_truck_gets_a_full_direct_trip_first(self) -> None:
        routes = ExactRouter().route({1: 1500, 2: 100}, DISTANCES, TRUCK)
        self.assertEqual(delivered(routes), {1: 1500, 2: 100})
        self.assertTrue(all(route.units <= CAPACITY for route in routes))

    def test_route_limit_splits_a_tour_that_capacity_would_allow(self) -> None:
        loads = {store: 100 for store in range(1, 6)}
        unlimited = ExactRouter().route(loads, DISTANCES, TRUCK)
        limited = ExactRouter().route(loads, DISTANCES, TruckLimits(CAPACITY, max_route_km=250))
        self.assertGreater(total_km(unlimited), 250)
        self.assertEqual(len(limited), 2)
        self.assertTrue(all(DISTANCES.route_km(route) <= 250 for route in limited))
        self.assertGreater(total_km(limited), total_km(unlimited))

    def test_refuses_problems_too_large_to_solve_exactly(self) -> None:
        with self.assertRaises(TooManyStoresError):
            ExactRouter(max_stores=3).route({s: 10 for s in range(1, 6)}, DISTANCES, TRUCK)


class AcoRouterTest(unittest.TestCase):
    def test_delivers_every_load_within_truck_capacity(self) -> None:
        loads = {1: 400, 2: 400, 3: 400, 4: 600, 5: 600}
        routes = AcoRouter().route(loads, DISTANCES, TRUCK)
        self.assertEqual(delivered(routes), loads)
        self.assertTrue(all(route.units <= CAPACITY for route in routes))

    def test_respects_the_route_limit_and_matches_the_optimum(self) -> None:
        loads = {store: 100 for store in range(1, 6)}
        limits = TruckLimits(CAPACITY, max_route_km=250)
        routes = AcoRouter().route(loads, DISTANCES, limits)
        self.assertEqual(delivered(routes), loads)
        self.assertTrue(all(DISTANCES.route_km(route) <= 250 for route in routes))
        self.assertEqual(total_km(routes), total_km(ExactRouter().route(loads, DISTANCES, limits)))

    def test_fails_clearly_when_a_store_is_beyond_the_route_limit(self) -> None:
        with self.assertRaises(ValueError):
            AcoRouter().route({1: 100}, DISTANCES, TruckLimits(CAPACITY, max_route_km=150))

    def test_same_seed_gives_the_same_routes(self) -> None:
        loads = {1: 400, 2: 400, 3: 400, 4: 600, 5: 600}
        first = AcoRouter(AcoSettings(seed=7)).route(loads, DISTANCES, TRUCK)
        second = AcoRouter(AcoSettings(seed=7)).route(loads, DISTANCES, TRUCK)
        self.assertEqual(first, second)

    def test_finds_the_optimum_on_a_small_clustered_problem(self) -> None:
        loads = {1: 400, 2: 400, 3: 400, 4: 600, 5: 600}
        aco = total_km(AcoRouter().route(loads, DISTANCES, TRUCK))
        exact = total_km(ExactRouter().route(loads, DISTANCES, TRUCK))
        self.assertEqual(aco, exact)

    def test_stays_within_five_percent_of_the_optimum_on_random_problems(self) -> None:
        generator = random.Random(3)
        for _ in range(10):
            points = {0: (0, 0)}
            points.update({s: (generator.randint(-300, 300), generator.randint(-300, 300)) for s in range(1, 9)})
            distances = grid_distances(points)
            loads = {store: generator.randint(100, 600) for store in range(1, 9)}
            aco = total_km(AcoRouter().route(loads, distances, TRUCK), distances)
            exact = total_km(ExactRouter().route(loads, distances, TRUCK), distances)
            self.assertGreaterEqual(aco, exact)
            self.assertLessEqual(aco, exact * 1.05)

    def test_single_store_is_one_round_trip(self) -> None:
        routes = AcoRouter().route({4: 300}, DISTANCES, TRUCK)
        self.assertEqual(total_km(routes), 160)


def heuristic_routers() -> dict[str, Router]:
    return {
        "nearest neighbour": NearestNeighbourRouter(),
        "savings": SavingsRouter(),
        "savings + local search": SavingsRouter(local_search=True),
        "genetic": GeneticRouter(),
        "genetic + local search": GeneticRouter(GeneticSettings(local_search=True)),
        "ant colony": AcoRouter(),
    }


def random_problem(generator: random.Random) -> tuple[DistanceMatrix, dict[int, int]]:
    points = {0: (0, 0)}
    points.update({s: (generator.randint(-300, 300), generator.randint(-300, 300)) for s in range(1, 9)})
    return grid_distances(points), {store: generator.randint(100, 600) for store in range(1, 9)}


class EveryHeuristicRouterTest(unittest.TestCase):
    def test_delivers_every_load_within_capacity_and_route_limit(self) -> None:
        loads = {1: 400, 2: 400, 3: 400, 4: 600, 5: 600}
        limits = TruckLimits(CAPACITY, max_route_km=250)
        for name, router in heuristic_routers().items():
            with self.subTest(router=name):
                routes = router.route(loads, DISTANCES, limits)
                self.assertEqual(delivered(routes), loads)
                self.assertTrue(all(route.units <= CAPACITY for route in routes))
                self.assertTrue(all(DISTANCES.route_km(route) <= 250 for route in routes))

    def test_is_never_better_than_the_exact_optimum(self) -> None:
        generator = random.Random(11)
        for _ in range(5):
            distances, loads = random_problem(generator)
            exact = total_km(ExactRouter().route(loads, distances, TRUCK), distances)
            for name, router in heuristic_routers().items():
                with self.subTest(router=name):
                    km = total_km(router.route(loads, distances, TRUCK), distances)
                    self.assertGreaterEqual(km, exact)

    def test_same_problem_gives_the_same_routes(self) -> None:
        loads = {1: 400, 2: 400, 3: 400, 4: 600, 5: 600}
        for name, router in heuristic_routers().items():
            with self.subTest(router=name):
                self.assertEqual(
                    router.route(loads, DISTANCES, TRUCK), router.route(loads, DISTANCES, TRUCK)
                )

    def test_handles_a_single_store_and_an_oversized_load(self) -> None:
        for name, router in heuristic_routers().items():
            with self.subTest(router=name):
                self.assertEqual(total_km(router.route({4: 300}, DISTANCES, TRUCK)), 160)
                routes = router.route({1: 1500, 2: 100}, DISTANCES, TRUCK)
                self.assertEqual(delivered(routes), {1: 1500, 2: 100})

    def test_uses_no_more_trucks_than_the_fleet_has(self) -> None:
        # 2,400 units need two trucks. Without a fleet limit some methods may use three.
        loads = {1: 400, 2: 400, 3: 400, 4: 600, 5: 600}
        two_trucks = TruckLimits(CAPACITY, max_trucks=2)
        for name, router in heuristic_routers().items():
            with self.subTest(router=name):
                routes = router.route(loads, DISTANCES, two_trucks)
                self.assertLessEqual(len(routes), 2)
                self.assertEqual(delivered(routes), loads)

    def test_reports_a_fleet_that_is_too_small(self) -> None:
        loads = {1: 400, 2: 400, 3: 400, 4: 600, 5: 600}
        one_truck = TruckLimits(CAPACITY, max_trucks=1)
        for name, router in heuristic_routers().items():
            with self.subTest(router=name):
                with self.assertRaises(FleetTooSmallError):
                    router.route(loads, DISTANCES, one_truck)

    def test_enforces_fleet_and_route_limits_on_full_direct_truckloads(self) -> None:
        all_routers: dict[str, Router] = {
            **heuristic_routers(),
            "exact": ExactRouter(),
            "direct": DirectRouter(),
        }
        for name, router in all_routers.items():
            with self.subTest(router=name, case="full_trucks_over_fleet"):
                with self.assertRaises(FleetTooSmallError):
                    router.route({1: 2400}, DISTANCES, TruckLimits(CAPACITY, max_trucks=1))
            with self.subTest(router=name, case="full_truck_over_max_km"):
                with self.assertRaises(ValueError):
                    router.route({1: 1200}, DISTANCES, TruckLimits(CAPACITY, max_route_km=150))
            with self.subTest(router=name, case="unreachable_store_is_value_error"):
                with self.assertRaises(ValueError) as ctx:
                    router.route({1: 100}, DISTANCES, TruckLimits(CAPACITY, max_route_km=150))
                self.assertNotIsInstance(ctx.exception, FleetTooSmallError)

    def test_repacks_three_routes_into_two_feasible_trucks(self) -> None:
        # 500*4 + 200*2 = 2,400 fits in two 1,200-unit trucks by splitting the small cluster across both.
        pts = {0: (0, 0), 1: (100, 0), 2: (102, 0), 3: (-100, 0), 4: (-102, 0), 5: (0, 100), 6: (2, 100)}
        dists = grid_distances(pts)
        loads = {1: 500, 2: 500, 3: 500, 4: 500, 5: 200, 6: 200}
        two_trucks = TruckLimits(CAPACITY, max_trucks=2)
        for name, router in heuristic_routers().items():
            with self.subTest(router=name):
                routes = router.route(loads, dists, two_trucks)
                self.assertEqual(len(routes), 2)
                self.assertEqual(delivered(routes), loads)


class FleetLimitTest(unittest.TestCase):
    def test_exact_router_finds_the_best_plan_for_the_fleet(self) -> None:
        # Unlimited, the 250 km limit gives one truck per cluster. A third truck adds nothing.
        loads = {store: 100 for store in range(1, 6)}
        limited_km = TruckLimits(CAPACITY, max_route_km=250)
        two_trucks = TruckLimits(CAPACITY, max_route_km=250, max_trucks=2)
        self.assertEqual(
            total_km(ExactRouter().route(loads, DISTANCES, two_trucks)),
            total_km(ExactRouter().route(loads, DISTANCES, limited_km)),
        )

    def test_exact_router_reports_a_fleet_that_is_too_small(self) -> None:
        loads = {store: 100 for store in range(1, 6)}
        one_truck = TruckLimits(CAPACITY, max_route_km=250, max_trucks=1)
        with self.assertRaises(FleetTooSmallError):
            ExactRouter().route(loads, DISTANCES, one_truck)

    def test_direct_router_needs_one_truck_per_store(self) -> None:
        with self.assertRaises(FleetTooSmallError):
            DirectRouter().route({1: 100, 2: 100}, DISTANCES, TruckLimits(CAPACITY, max_trucks=1))


class SavingsRouterTest(unittest.TestCase):
    def test_joins_the_stores_of_each_cluster(self) -> None:
        loads = {1: 400, 2: 400, 3: 400, 4: 600, 5: 600}
        routes = SavingsRouter().route(loads, DISTANCES, TRUCK)
        clusters = sorted(sorted(stop.store_id for stop in route.stops) for route in routes)
        self.assertEqual(clusters, [[1, 2, 3], [4, 5]])

    def test_local_search_never_makes_the_plan_longer(self) -> None:
        generator = random.Random(5)
        for _ in range(5):
            distances, loads = random_problem(generator)
            plain = total_km(SavingsRouter().route(loads, distances, TRUCK), distances)
            improved = total_km(SavingsRouter(local_search=True).route(loads, distances, TRUCK), distances)
            self.assertLessEqual(improved, plain)

    def test_does_not_merge_negative_saving_pairs(self) -> None:
        non_metric = DistanceMatrix(
            {(0, 1): 10, (1, 0): 10, (0, 2): 10, (2, 0): 10, (1, 2): 100, (2, 1): 100}
        )
        routes = SavingsRouter().route({1: 100, 2: 100}, non_metric, TRUCK)
        self.assertEqual(total_km(routes, non_metric), 40)


class ImproveRoutesTest(unittest.TestCase):
    def test_moves_a_store_to_the_route_that_passes_next_to_it(self) -> None:
        loads = {store: 100 for store in range(1, 6)}
        # Store 4 sits in the other cluster and is carried by the wrong truck.
        badly_split = [[1, 2, 4], [3, 5]]
        improved = improve_routes(badly_split, loads, DISTANCES, TRUCK)
        before = sum(path_km(path, DISTANCES) for path in badly_split)
        after = sum(path_km(path, DISTANCES) for path in improved)
        self.assertLess(after, before)
        self.assertEqual(sorted(store for path in improved for store in path), [1, 2, 3, 4, 5])


class TwoOptTest(unittest.TestCase):
    def test_removes_a_crossing(self) -> None:
        crossed = [1, 4, 2, 5, 3]
        improved = two_opt(crossed, DISTANCES)
        self.assertLess(path_km(improved, DISTANCES), path_km(crossed, DISTANCES))
        self.assertEqual(sorted(improved), sorted(crossed))

    def test_leaves_an_optimal_route_unchanged(self) -> None:
        self.assertEqual(two_opt([4, 5], DISTANCES), [4, 5])


class RouterWithReferenceTest(unittest.TestCase):
    def test_records_the_extra_km_of_the_router_over_the_reference(self) -> None:
        router = RouterWithReference(DirectRouter(), ExactRouter())
        router.route({1: 100, 2: 100}, DISTANCES, TRUCK)
        self.assertEqual(router.gap.days_compared, 1)
        self.assertEqual(router.gap.router_km, 200 + 220)
        self.assertEqual(router.gap.optimal_km, 220)
        self.assertAlmostEqual(router.gap.gap, 420 / 220 - 1)

    def test_days_too_large_for_the_reference_are_counted_as_skipped(self) -> None:
        router = RouterWithReference(DirectRouter(), ExactRouter(max_stores=1))
        router.route({1: 100, 2: 100}, DISTANCES, TRUCK)
        self.assertEqual(router.gap.days_skipped, 1)
        self.assertEqual(router.gap.days_compared, 0)


if __name__ == "__main__":
    unittest.main()
