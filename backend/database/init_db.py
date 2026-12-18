"""CLI helper to initialize the MySQL database and tables."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import Config
from backend.database.connection import DatabaseManager


def main() -> None:
    cfg = Config()
    db_manager = DatabaseManager(cfg)
    db_manager.ensure_schema()
    print(f"MySQL database '{cfg.MYSQL_DATABASE}' and tables initialized successfully.")


if __name__ == "__main__":
    main()
