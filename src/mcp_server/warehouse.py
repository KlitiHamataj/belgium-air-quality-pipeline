"""Find and open the DuckDB warehouse for the MCP server."""

import logging
import os
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import duckdb
import httpx

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = PROJECT_ROOT / "data" / "warehouse" / "air_quality.duckdb"

WAREHOUSE_URL = os.getenv(
    "WAREHOUSE_URL",
    "https://github.com/KlitiHamataj/belgium-air-quality-pipeline"
    "/releases/download/data-latest/air_quality.duckdb",
)
CACHE_PATH = Path.home() / ".cache" / "belgium-air-quality" / "air_quality.duckdb"
CACHE_MAX_AGE_SECONDS = 3600
DOWNLOAD_TIMEOUT_SECONDS = 15

_download_lock = threading.Lock()


def _cache_is_fresh() -> bool:
    """Return true if the cached warehouse was downloaded within the last hour"""
    if not CACHE_PATH.exists():
        return False
    age_seconds = time.time() - CACHE_PATH.stat().st_mtime
    return age_seconds < CACHE_MAX_AGE_SECONDS

def _download_warehouse() -> None:
    """Download the published warehouse and swap it into the cache"""
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_PATH.with_name(f"Download-{os.getpid()}.tmp")
    try:
        with httpx.stream(
            "GET", WAREHOUSE_URL, follow_redirects=True, timeout=DOWNLOAD_TIMEOUT_SECONDS
        ) as response:
            response.raise_for_status()
            with tmp.open("wb") as file:
                for chunk in response.iter_bytes():
                    file.write(chunk)
        os.replace(tmp, CACHE_PATH)
    finally:
        tmp.unlink(missing_ok=True)


def get_warehouse_path() -> Path:
    """Return the path of the warehouse to query, refreshing the cache if it is old."""
    with _download_lock:
        if not _cache_is_fresh():
            try:
                _download_warehouse()
            except (httpx.HTTPError, OSError) as error:
                logger.warning("Could not download the latest warehouse: %s", error)

    if CACHE_PATH.exists():
        return CACHE_PATH
    return DB_PATH


@contextmanager
def connect() -> Iterator[duckdb.DuckDBPyConnection]:
    """Open the warehouse read only and close it when the caller is done"""
    con = duckdb.connect(str(get_warehouse_path()), read_only=True)
    try:
        yield con
    finally:
        con.close()
