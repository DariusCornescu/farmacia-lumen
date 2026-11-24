import unittest
from pathlib import Path

from lumen.metrics import MetricsCollector
from lumen.policies.baseline import BaselinePolicy
from lumen.routing.direct import DirectRouter
from lumen.scenario import load_scenario
from lumen.simulator import Simulator
from lumen.verification import LogRecorder, compare_snapshots, read_logged_snapshot

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "problema3.db"


@unittest.skipUnless(DB_PATH.exists(), "database not built; run prepare_db.py")
class BaselineReproductionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.scenario = load_scenario(DB_PATH)
        cls.collector = MetricsCollector()
        cls.recorder = LogRecorder()
        Simulator(
            cls.scenario, BaselinePolicy(), DirectRouter(), observers=(cls.collector, cls.recorder)
        ).run()

    def test_every_logged_row_is_reproduced(self) -> None:
        logged = read_logged_snapshot(DB_PATH, self.scenario.first_day)
        failed = [
            result.name
            for result in compare_snapshots(logged, self.recorder.snapshot())
            if not result.passed
        ]
        self.assertEqual(failed, [])

    def test_headline_metrics_match_the_audit(self) -> None:
        metrics = self.collector.metrics
        self.assertEqual(metrics.out_of_stock_episodes, 70_994)
        self.assertEqual(metrics.km_driven, 921_800)
        self.assertEqual(metrics.trips, 1_900)
        self.assertEqual(metrics.expired_units_depot, 8_002)
        self.assertEqual(metrics.expired_units_stores, 2_582)
        self.assertEqual(metrics.lost_sales_units, 0)


if __name__ == "__main__":
    unittest.main()
