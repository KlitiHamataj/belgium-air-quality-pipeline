"""MCP server exposing air quality data to AI assistants"""

from typing import Any

from mcp.server import MCPServer

from src.mcp_server.queries import data_status, find_stations_by_name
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


if __name__ == "__main__":
    mcp.run()
