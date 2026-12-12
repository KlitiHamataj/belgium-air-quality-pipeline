"""MCP server exposing air quality data to AI assistants"""

from datetime import date
from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from src.mcp_server.queries import (
    data_status,
    find_stations_by_name,
    find_stations_nearby,
    ranked_stations,
    station_daily,
    station_label,
)
from src.mcp_server.warehouse import connect

mcp = MCPServer("belgium-air-quality")

@mcp.tool()
def get_data_status() -> dict[str, Any]:
    """Get the date range and the number of stations in air quality data

       Call this first to check how recent the data is, for example before answering a question
       about today or the latest air quality
    """
    with connect() as con:
        return data_status(con)

@mcp.tool()
def find_stations(name: str) -> dict[str, Any]:
    """Find Belgian air quality stations by name, to get their station_id.

    Matches any part of the station label, ignoring case and accents. Labels use
    local names: "Gent" not "Ghent", "Antwerpen" not "Antwerp", "Liège" or "Liege".
    Many Brussels stations are labelled by commune only, such as "Uccle" or "Ixelles".
    """
    with connect() as con:
        stations = find_stations_by_name(con, name)

    if not stations:
        return {
            "stations": [],
            "hint": f"No station matches '{name}'. Try the Dutch or French place name.",
        }
    return {"stations": stations}


@mcp.tool()
def find_nearby_stations(
    lat: Annotated[float, Field(ge=-90, le=90, description="Latitude, e.g. 50.85")],
    lon: Annotated[float, Field(ge=-180, le=180, description="Longitude, e.g. 4.35")],
    radius_km: Annotated[float, Field(gt=0, le=100, description="Search radius in km")] = 10,
    limit: Annotated[int, Field(ge=1, le=50, description="Maximum stations to return")] = 10,
) -> dict[str, Any]:
    """Find Belgian air quality stations near a location, closest first.

    Use this for a city, address or landmark: pass its approximate coordinates.
    Best choice for Brussels, whose stations are labelled with many different names.
    """
    with connect() as con:
        stations = find_stations_nearby(con, lat, lon, radius_km, limit)

    if not stations:
        return {
            "stations": [],
            "hint": f"No station within {radius_km} km. Try a larger radius_km, up to 100.",
        }
    return {"stations": stations}


@mcp.tool()
def get_station_daily(
    station_id: Annotated[str, Field(description="ID from a find tool, e.g. '1110'")],
    start_date: Annotated[date | None, Field(description="First day, YYYY-MM-DD")] = None,
    end_date: Annotated[date | None, Field(description="Last day, YYYY-MM-DD")] = None,
    limit: Annotated[int, Field(ge=1, le=90, description="Maximum days to return")] = 14,
) -> dict[str, Any]:
    """Get daily air quality and weather for one Belgian station, newest day first.

    Get the station_id from find_stations or find_nearby_stations first.

    belaqi runs from 1 (best) to 10 (worst). It follows IRCEL-CELINE's daily index
    (revised 2022) computed from this pipeline's data, so it can differ from
    IRCEL-CELINE's published values. It only covers the pollutants that station
    measures, so say which ones when comparing stations.
    pm25, pm10, no2 and o3 are daily averages in µg/m³. null means not measured, not zero.
    measurement_count is the number of hourly readings across all pollutants. A full
    day has about 24 per pollutant, so a low count means the day is incomplete.
    """
    if start_date and end_date and start_date > end_date:
        raise ToolError("start_date must not be after end_date.")

    with connect() as con:
        label = station_label(con, station_id)
        if label is None:
            raise ToolError(f"No station with ID '{station_id}'. Use find_stations to get one.")
        days = station_daily(con, station_id, start_date, end_date, limit + 1)

    return {
        "station_id": station_id,
        "station_label": label,
        "days": days[:limit],
        "truncated": len(days) > limit,
    }

@mcp.tool()
def rank_stations(
    pollutant: Annotated[
        Literal["pm25", "pm10", "no2", "o3"], Field(description="Pollutant to rank by")
    ],
    worst_first: Annotated[
        bool, Field(description="True for most polluted first, False for cleanest first")
    ] = True,
    start_date: Annotated[date | None, Field(description="First day, YYYY-MM-DD")] = None,
    end_date: Annotated[date | None, Field(description="Last day, YYYY-MM-DD")] = None,
    limit: Annotated[int, Field(ge=1, le=50, description="Maximum stations to return")] = 10,
) -> dict[str, Any]:
    """Rank Belgian air quality stations by their average level of one pollutant.

    Use this to find the most polluted or cleanest places, or to compare places.
    Without dates, it covers all available data.

    mean_value and highest_day are daily averages in µg/m³. Only stations that measure
    the pollutant on at least half as many days as the best-covered station are ranked.
    For overall air quality, pm25 is a good default; say which pollutant you used.
    """
    if start_date and end_date and start_date > end_date:
        raise ToolError("start_date must not be after end_date.")

    with connect() as con:
        stations = ranked_stations(con, pollutant, worst_first, start_date, end_date, limit)

    if not stations:
        return {
            "stations": [],
            "hint": "No data for those dates. Use get_data_status to see the available period.",
        }
    return {"pollutant": pollutant, "unit": "µg/m³", "stations": stations}

if __name__ == "__main__":
    mcp.run()
