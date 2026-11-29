"""Extract the SQL dump and build the local SQLite database the simulator reads.

Both outputs land in `data/`, which is gitignored.
"""

from __future__ import annotations

import argparse
import sqlite3
import tarfile
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
ARCHIVE_PATH = PROJECT_DIR / "problema3_database.sql.tar.gz"
DATA_DIR = PROJECT_DIR / "data"
DUMP_NAME = "problema3_database.sql"
DEFAULT_DB_PATH = DATA_DIR / "problema3.db"


def extract_dump(archive_path: Path, target_dir: Path) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive_path, "r:gz") as archive:
        archive.extract(DUMP_NAME, target_dir, filter="data")
    return target_dir / DUMP_NAME


def build_database(dump_path: Path, db_path: Path) -> None:
    db_path.unlink(missing_ok=True)
    connection = sqlite3.connect(db_path)
    try:
        connection.executescript(dump_path.read_text(encoding="utf-8"))
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="output database path")
    args = parser.parse_args()

    dump_path = extract_dump(ARCHIVE_PATH, DATA_DIR)
    build_database(dump_path, args.db)
    print(f"Database ready at {args.db}")


if __name__ == "__main__":
    main()
