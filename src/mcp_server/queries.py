"""SQL queries behind the MCP server"""

from datetime import date
from typing import Any

import duckdb

DATA_STATUS_SQL = """
    select
        min(measurement_date) as first_date,
        max(measurement_date) as latest_date,
        count(distinct station_id) as station_count
    from main_marts.mart_daily_aqi
"""

def data_status(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    """Return the period covered by the warehouse and the number of stations on it"""
    first_date, latest_date, station_count = con.execute(DATA_STATUS_SQL).fetchone()
    return {
        "first_date": first_date,
        "latest_date": latest_date,
        "station_count": station_count,
        "days_since_latest": (date.today() - latest_date).days,
    }

def _fetch_dicts(
    con: duckdb.DuckDBPyConnection, sql: str, params: list[Any]
) -> list[dict[str, Any]]:
    """Run a query and return each row as a dict keyed by column name."""
    cursor = con.execute(sql, params)
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]

FIND_STATIONS_SQL = """
    select
        station_id,
        station_label,
        round(station_lat, 4) as latitude,
        round(station_lon, 4) as longitude,
        last_measurement
    from main_marts.mart_station_summary
    where contains(strip_accents(lower(station_label)), strip_accents(lower(?)))
    order by station_label
"""


def find_stations_by_name(con: duckdb.DuckDBPyConnection, name: str) -> list[dict[str, Any]]:
    """Return the stations whose label contains the name, ignoring case and accents."""
    return _fetch_dicts(con, FIND_STATIONS_SQL, [name.strip()])
