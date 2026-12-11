"""MCP server exposing air quality data to AI assistants"""

from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from src.mcp_server.queries import data_status, find_stations_by_name, find_stations_nearby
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


if __name__ == "__main__":
    mcp.run()
