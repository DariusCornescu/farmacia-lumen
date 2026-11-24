"""Run the baseline policy through the simulator and check it reproduces the database logs."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from lumen.metrics import MetricsCollector, format_report
from lumen.policies.baseline import BaselinePolicy
from lumen.routing.direct import DirectRouter
from lumen.scenario import load_scenario
from lumen.simulator import Simulator
from lumen.verification import LogRecorder, compare_snapshots, format_check, read_logged_snapshot

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "problema3.db"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="SQLite database path")
    args = parser.parse_args()
    if not args.db.exists():
        print(f"Database not found at {args.db}. Run prepare_db.py first.", file=sys.stderr)
        return 2

    scenario = load_scenario(args.db)
    metrics = MetricsCollector()
    recorder = LogRecorder()
    Simulator(scenario, BaselinePolicy(), DirectRouter(), observers=(metrics, recorder)).run()

    print(format_report(f"Baseline, {scenario.first_day} to {scenario.last_day}", metrics.metrics))
    print()
    results = compare_snapshots(read_logged_snapshot(args.db, scenario.first_day), recorder.snapshot())
    for result in results:
        print(format_check(result))

    if all(result.passed for result in results):
        print("\nThe simulator reproduces every logged row.")
        return 0
    print("\nThe simulator does NOT reproduce the logs. See the differences above.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
