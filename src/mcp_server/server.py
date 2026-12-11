"""MCP server exposing air quality data to AI assistants"""

from typing import Any

from mcp.server import MCPServer

from src.mcp_server.queries import data_status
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


if __name__ == "__main__":
    mcp.run()
