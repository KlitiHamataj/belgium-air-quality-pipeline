"""Find and open the DuckDB warehouse for the MCP server."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = PROJECT_ROOT / "data" / "warehouse" / "air_quality.duckdb"


def get_warehouse_path() -> Path:
    """Return the path of the warehouse to query"""
    return DB_PATH


@contextmanager
def connect() -> Iterator[duckdb.DuckDBPyConnection]:
    """Open the warehouse read only and close it when the caller is done"""
    con = duckdb.connect(str(get_warehouse_path()), read_only=True)
    try:
        yield con
    finally:
        con.close()
