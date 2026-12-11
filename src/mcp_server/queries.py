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
