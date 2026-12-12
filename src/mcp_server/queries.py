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
    con: duckdb.DuckDBPyConnection, sql: str, params: list[Any] | dict[str, Any]):
    """Run a query and return each row as a dict keyed by column name."""
    cursor = con.execute(sql, params)
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]

FIND_STATIONS_SQL = """
    with search as (
        select trim(regexp_replace(strip_accents(lower($name)), '[^a-z0-9]+', ' ', 'g')) as words
    )
    select
        station_id,
        station_label,
        round(station_lat, 4) as latitude,
        round(station_lon, 4) as longitude,
        last_measurement
    from main_marts.mart_station_summary, search
    where search.words <> ''
        and contains(
            ' ' || regexp_replace(strip_accents(lower(station_label)), '[^a-z0-9]+', ' ', 'g'),
            ' ' || search.words
        )
    order by station_label
"""


def find_stations_by_name(con: duckdb.DuckDBPyConnection, name: str) -> list[dict[str, Any]]:
    """Return the stations with a word in their label that starts with the name.

    Case, accents and punctuation are ignored, so "liege" finds "Liège (ISSeP)",
    and "gent" finds "Gent" but not "Régent".
    """
    return _fetch_dicts(con, FIND_STATIONS_SQL, {"name": name})

FIND_NEARBY_SQL = """
    with distances as (
        select
            station_id,
            station_label,
            last_measurement,
            6371 * acos(least(1, greatest(-1,
                cos(radians($lat)) * cos(radians(station_lat))
                * cos(radians(station_lon) - radians($lon))
                + sin(radians($lat)) * sin(radians(station_lat))
            ))) as km
        from main_marts.mart_station_summary
    )
    select station_id, station_label, round(km, 1) as distance_km, last_measurement
    from distances
    where km <= $radius_km
    order by km
    limit $limit
"""


def find_stations_nearby(
    con: duckdb.DuckDBPyConnection, lat: float, lon: float, radius_km: float, limit: int
) -> list[dict[str, Any]]:
    """Return the stations within radius_km of a point, closest first."""
    params = {"lat": lat, "lon": lon, "radius_km": radius_km, "limit": limit}
    return _fetch_dicts(con, FIND_NEARBY_SQL, params)

STATION_LABEL_SQL = """
    select station_label
    from main_marts.mart_station_summary
    where station_id = ?
"""

STATION_DAILY_SQL = """
    select
        measurement_date as date,
        belaqi_overall as belaqi,
        belaqi_label,
        round(avg_pm25, 1) as pm25,
        round(avg_pm10, 1) as pm10,
        round(avg_no2, 1) as no2,
        round(avg_o3, 1) as o3,
        round(avg_temperature, 1) as temperature_c,
        round(avg_wind_speed, 1) as wind_speed_kmh,
        measurement_count
    from main_marts.mart_daily_aqi
    where station_id = $station_id
        and ($start_date is null or measurement_date >= $start_date)
        and ($end_date is null or measurement_date <= $end_date)
    order by measurement_date desc
    limit $limit
"""

def station_label(con: duckdb.DuckDBPyConnection, station_id: str) -> str | None:
    """Return the station's label, or None if there is no such station."""
    row = con.execute(STATION_LABEL_SQL, [station_id]).fetchone()
    return row[0] if row else None


def station_daily(
    con: duckdb.DuckDBPyConnection,
    station_id: str,
    start_date: date | None,
    end_date: date | None,
    limit: int,
) -> list[dict[str, Any]]:
    """Return a station's daily air quality, newest day first."""
    params = {
        "station_id": station_id,
        "start_date": start_date,
        "end_date": end_date,
        "limit": limit,
    }
    return _fetch_dicts(con, STATION_DAILY_SQL, params)

POLLUTANT_COLUMNS = {
    "pm25": "avg_pm25",
    "pm10": "avg_pm10",
    "no2": "avg_no2",
    "o3": "avg_o3",
}

RANK_STATIONS_SQL = """
    with averages as (
        select
            station_id,
            any_value(station_label) as station_label,
            avg({column}) as mean_value,
            max({column}) as max_value,
            count({column}) as days_measured
        from main_marts.mart_daily_aqi
        where ($start_date is null or measurement_date >= $start_date)
            and ($end_date is null or measurement_date <= $end_date)
        group by station_id
    )
    select
        station_id,
        station_label,
        round(mean_value, 1) as mean_value,
        round(max_value, 1) as highest_day,
        days_measured
    from averages
    where days_measured > 0
        and days_measured >= 0.5 * (select max(days_measured) from averages)
    order by averages.mean_value {direction}, station_id
    limit $limit
"""

def ranked_stations(
    con: duckdb.DuckDBPyConnection,
    pollutant: str,
    worst_first: bool,
    start_date: date | None,
    end_date: date | None,
    limit: int,
) -> list[dict[str, Any]]:
    """Return stations ranked by their average level of one pollutant."""
    sql = RANK_STATIONS_SQL.format(
        column=POLLUTANT_COLUMNS[pollutant],
        direction="desc" if worst_first else "asc",
    )
    params = {"start_date": start_date, "end_date": end_date, "limit": limit}
    return _fetch_dicts(con, sql, params)
