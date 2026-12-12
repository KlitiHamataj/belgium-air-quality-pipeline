"""Tests for the MCP server, run against a small temporary warehouse."""

import asyncio
from datetime import date

import duckdb
import pytest
from mcp import Client
from mcp.types import CallToolResult, TextContent

from src.mcp_server import warehouse
from src.mcp_server.server import mcp


@pytest.fixture(autouse=True)
def test_warehouse(tmp_path, monkeypatch):
    """Point the server at a temporary warehouse with three stations."""
    path = tmp_path / "air_quality.duckdb"
    con = duckdb.connect(str(path))
    con.execute("CREATE SCHEMA main_marts")
    con.execute("""
        CREATE TABLE main_marts.mart_station_summary AS
        SELECT * FROM (VALUES
            ('1', '43H201 - Liège', 50.6250, 5.5475, DATE '2026-01-03'),
            ('2', '44R701 - Gent',  51.0584, 3.7293, DATE '2026-01-03'),
            ('3', '47E009 - Zemst', 50.954916687944355, 4.435416984927747, DATE '2026-01-01')
        ) AS t (station_id, station_label, station_lat, station_lon, last_measurement)
    """)
    con.execute("""
        CREATE TABLE main_marts.mart_daily_aqi AS
        SELECT
            * REPLACE (avg_pm25::DOUBLE AS avg_pm25, avg_no2::DOUBLE AS avg_no2),
            NULL::DOUBLE AS avg_pm10,
            NULL::DOUBLE AS avg_o3,
            8.0::DOUBLE AS avg_temperature,
            12.0::DOUBLE AS avg_wind_speed,
            24 AS measurement_count
        FROM (VALUES
            ('1', '43H201 - Liège', DATE '2026-01-01', 10.0, 20.0, 2, 'Very Good'),
            ('1', '43H201 - Liège', DATE '2026-01-02', 20.0, 20.0, 4, 'Good'),
            ('1', '43H201 - Liège', DATE '2026-01-03', 30.0, 20.0, 5, 'Moderate'),
            ('2', '44R701 - Gent',  DATE '2026-01-01',  5.0, NULL, 1, 'Very Good'),
            ('2', '44R701 - Gent',  DATE '2026-01-02',  5.0, NULL, 1, 'Very Good'),
            ('2', '44R701 - Gent',  DATE '2026-01-03',  5.0, NULL, 1, 'Very Good'),
            ('3', '47E009 - Zemst', DATE '2026-01-01', 99.0, 30.0, 10, 'Horrible')
        ) AS t (
            station_id, station_label, measurement_date,
            avg_pm25, avg_no2, belaqi_overall, belaqi_label
        )
    """)
    con.close()
    monkeypatch.setattr(warehouse, "get_warehouse_path", lambda: path)

def call_tool(tool, **args):
    """Call a tool the way a real MCP client does."""

    async def run():
        async with Client(mcp) as client:
            return await client.call_tool(tool, args)

    return asyncio.run(run())


def text_of(result: CallToolResult) -> str:
    """Return the text of a tool result, such as an error message."""
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text


def call_ok(tool, **args):
    """Call a tool that should succeed, and return its data."""
    result = call_tool(tool, **args)
    assert not result.is_error, text_of(result)
    return result.structured_content


def station_ids(data):
    return [station["station_id"] for station in data["stations"]]


def test_server_exposes_the_expected_tools():
    async def run():
        async with Client(mcp) as client:
            return (await client.list_tools()).tools

    tools = asyncio.run(run())

    assert {tool.name for tool in tools} == {
        "get_data_status",
        "find_stations",
        "find_nearby_stations",
        "get_station_daily",
        "rank_stations",
    }
    assert all(tool.description for tool in tools)


def test_data_status():
    data = call_ok("get_data_status")

    assert data["first_date"] == "2026-01-01"
    assert data["latest_date"] == "2026-01-03"
    assert data["station_count"] == 3
    assert data["days_since_latest"] == (date.today() - date(2026, 1, 3)).days


@pytest.mark.parametrize("name", ["Liège", "liege", "LIEGE", " liege "])
def test_find_stations_ignores_case_accents_and_spaces(name):
    assert station_ids(call_ok("find_stations", name=name)) == ["1"]

def test_find_stations_matches_the_start_of_words_only():
    con = duckdb.connect(str(warehouse.get_warehouse_path()))
    con.execute("""
        INSERT INTO main_marts.mart_station_summary
        VALUES ('4', '41REG1 - Brussel (Bld du Régent)', 50.84, 4.37, DATE '2026-01-03')
    """)
    con.close()

    assert station_ids(call_ok("find_stations", name="gent")) == ["2"]
    assert station_ids(call_ok("find_stations", name="regent")) == ["4"]
    assert station_ids(call_ok("find_stations", name="bld du reg")) == ["4"]


@pytest.mark.parametrize("name", ["", "%", " - "])
def test_find_stations_needs_letters_or_digits(name):
    assert call_ok("find_stations", name=name)["stations"] == []


def test_find_stations_gives_a_hint_when_nothing_matches():
    data = call_ok("find_stations", name="Ghent")

    assert data["stations"] == []
    assert "Ghent" in data["hint"]

def test_nearby_stations_are_sorted_by_distance():
    data = call_ok("find_nearby_stations", lat=50.85, lon=4.35, radius_km=100)

    assert station_ids(data) == ["3", "2", "1"]
    assert data["stations"][0]["distance_km"] == pytest.approx(13, abs=0.5)


def test_nearby_respects_radius_and_limit():
    near = call_ok("find_nearby_stations", lat=50.85, lon=4.35, radius_km=20)
    first = call_ok("find_nearby_stations", lat=50.85, lon=4.35, radius_km=100, limit=1)

    assert station_ids(near) == ["3"]
    assert station_ids(first) == ["3"]


def test_nearby_works_at_the_exact_position_of_a_station():
    # At this point, rounding makes an unclamped acos() crash.
    data = call_ok("find_nearby_stations", lat=50.954916687944355, lon=4.435416984927747)

    assert data["stations"][0]["distance_km"] == 0


def test_nearby_rejects_an_impossible_latitude():
    assert call_tool("find_nearby_stations", lat=500, lon=4.35).is_error


def test_station_daily_returns_newest_first_and_reports_truncation():
    data = call_ok("get_station_daily", station_id="1", limit=2)

    assert [day["date"] for day in data["days"]] == ["2026-01-03", "2026-01-02"]
    assert data["truncated"] is True


def test_station_daily_filters_by_date():
    data = call_ok(
        "get_station_daily", station_id="1", start_date="2026-01-02", end_date="2026-01-02"
    )

    assert [day["pm25"] for day in data["days"]] == [20.0]
    assert data["truncated"] is False


def test_unmeasured_pollutant_is_null_not_zero():
    data = call_ok("get_station_daily", station_id="2", limit=1)

    assert data["days"][0]["no2"] is None


def test_unknown_station_tells_the_agent_what_to_do():
    result = call_tool("get_station_daily", station_id="9999")

    assert result.is_error
    assert "find_stations" in text_of(result)


@pytest.mark.parametrize(
    ("tool", "args"),
    [("get_station_daily", {"station_id": "1"}), ("rank_stations", {"pollutant": "pm25"})],
)
def test_reversed_dates_are_rejected(tool, args):
    result = call_tool(tool, start_date="2026-01-03", end_date="2026-01-01", **args)

    assert result.is_error
    assert "start_date" in text_of(result)

def test_rank_orders_by_pollution_and_skips_stations_with_little_data():
    # Station 3 has by far the worst PM2.5, but only on one day out of three.
    worst = call_ok("rank_stations", pollutant="pm25")
    cleanest = call_ok("rank_stations", pollutant="pm25", worst_first=False)

    assert station_ids(worst) == ["1", "2"]
    assert station_ids(cleanest) == ["2", "1"]
    assert worst["stations"][0]["mean_value"] == 20.0
    assert worst["stations"][0]["highest_day"] == 30.0


def test_rank_skips_stations_that_do_not_measure_the_pollutant():
    assert station_ids(call_ok("rank_stations", pollutant="no2")) == ["1"]


def test_rank_rejects_an_unknown_pollutant():
    assert call_tool("rank_stations", pollutant="lead").is_error
