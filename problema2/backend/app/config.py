"""Paths and fixed facts about the dataset."""

import os
from datetime import date
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent
DATA_DIR = PROJECT_DIR / "data"
ARCHIVE_PATH = PROJECT_DIR / "problema2_database.sql.tar.gz"
DUMP_NAME = "problema2_database.sql"
DB_PATH = Path(os.environ.get("LUMEN_DB", DATA_DIR / "lumen.db"))

# Sales cover full months only, from the first to the last day below.
DATA_START = date(2025, 5, 1)
DATA_END = date(2026, 10, 31)

PERIOD_OPTIONS = (3, 6, 18)
DEFAULT_PERIOD = 6

# Vite dev server origin, allowed to call the API during development.
DEV_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")

ASSISTANT_CLI = os.environ.get("LUMEN_ASSISTANT_CLI", "claude")
ASSISTANT_MODEL = os.environ.get("LUMEN_ASSISTANT_MODEL", "sonnet")
ASSISTANT_TIMEOUT_SECONDS = 45
# Spending caps in USD: one call, and everything the assistant spends in a calendar day.
ASSISTANT_MAX_CALL_USD = float(os.environ.get("LUMEN_ASSISTANT_MAX_CALL_USD", "0.10"))
ASSISTANT_DAILY_BUDGET_USD = float(os.environ.get("LUMEN_ASSISTANT_DAILY_BUDGET_USD", "2.00"))
# Per request. The instructions ask for two to five sentences (100–300 tokens); a longer answer is
# continued by the CLI a few times, so the real ceiling is a few times this.
ASSISTANT_MAX_OUTPUT_TOKENS = 1500
