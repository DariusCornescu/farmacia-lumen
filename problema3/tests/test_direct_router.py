import unittest

from lumen.domain import DistanceMatrix, Route, RouteStop, TruckLimits
from lumen.routing.direct import DirectRouter

DISTANCES = DistanceMatrix({(0, 1): 10, (1, 0): 10, (0, 2): 40, (2, 0): 40, (1, 2): 35, (2, 1): 35})


class DirectRouterTest(unittest.TestCase):
    def test_every_store_gets_its_own_round_trip(self) -> None:
        routes = DirectRouter().route({2: 300, 1: 100}, DISTANCES, TruckLimits(1200))
        self.assertEqual(
            routes, [Route((RouteStop(1, 100),)), Route((RouteStop(2, 300),))]
        )
        self.assertEqual([DISTANCES.route_km(route) for route in routes], [20, 80])

    def test_load_above_one_truck_is_split_into_several_trips(self) -> None:
        routes = DirectRouter().route({1: 2500}, DISTANCES, TruckLimits(1200))
        self.assertEqual([route.units for route in routes], [1200, 1200, 100])

    def test_multi_stop_route_km_follows_the_stop_order(self) -> None:
        route = Route((RouteStop(1, 100), RouteStop(2, 300)))
        self.assertEqual(DISTANCES.route_km(route), 10 + 35 + 40)


if __name__ == "__main__":
    unittest.main()
