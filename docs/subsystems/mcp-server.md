---
title: MCP server
type: subsystem
created: 2026-12-12
updated: 2026-12-12
sources:
  - code: src/mcp_server/server.py
  - code: src/mcp_server/queries.py
  - code: src/mcp_server/warehouse.py
  - code: tests/test_mcp_server.py
  - code: tests/test_mcp_warehouse.py
  - code: .mcp.json
  - ext:  https://py.sdk.modelcontextprotocol.io/
verified_at: 98164157
---

# MCP server

A read-only MCP server (stdio) that lets AI assistants query the dbt marts. It will also
be the tool layer for the planned agent, so its tool names and result fields are a
contract. User-facing setup is in the README's "MCP Server" section.

## How it fits

- Three layers: `src/mcp_server/warehouse.py` finds and opens the database,
  `src/mcp_server/queries.py` holds the SQL as plain functions that take a connection, and
  `src/mcp_server/server.py` wraps them as tools. Only the server module imports the MCP
  SDK, so the agent and tests can reuse the queries
- It reads the warehouse published by [[daily-refresh]], not the local file. The download
  is cached in `~/.cache/belgium-air-quality/` for an hour, written to a temp file and
  swapped in with `os.replace` (`src/mcp_server/warehouse.py:50`)
- If the download fails, it keeps using the old cache. With no cache at all, it falls back
  to the committed `data/warehouse/air_quality.duckdb` (stale, May 2026).
  `get_data_status` returns `days_since_latest`, so a client can tell
- Every connection is read-only (`src/mcp_server/warehouse.py:72`) and closed after each call
- Tool errors that the model can fix raise `ToolError` with a next step, such as an unknown
  station ID (`src/mcp_server/server.py:99`)
- Tests call the tools through a real MCP client against a small temporary warehouse
  (`tests/test_mcp_server.py`), so they need no network

> ⚠️ **Never write to stdout.** In a stdio server, stdout carries the protocol, so a
> stray `print()` corrupts it. Log with `logging`, which writes to stderr
> (`src/mcp_server/warehouse.py:62`).

> ⚠️ **Tool names and result fields are a contract.** Claude Code and the planned agent
> call tools by name and read fields by name. `test_server_exposes_the_expected_tools`
> (`tests/test_mcp_server.py:82`) fails on a rename; update every client with it.

> ⚠️ **Annotate tools as `-> dict[str, Any]`, not `-> dict`.** With a bare `dict`, the SDK
> returned only text and no structured content (checked with mcp 2.3.0).

> ⚠️ **Keep the clamp around `acos`** (`src/mcp_server/queries.py:67`). Rounding pushes the
> cosine just above 1 at a station's exact coordinates, and `acos` then errors. 4 live
> stations crashed this way, including Zemst, which
> `test_nearby_works_at_the_exact_position_of_a_station` uses. `/nearby` in
> `src/api/main.py` still has this bug.

> ⚠️ **`find_stations` matches the start of words, not any substring.** Plain substring
> matching found "Brussel (Bld du Régent)" for "gent". A name with no letters or digits
> must match nothing (`src/mcp_server/queries.py:44`); without that check, `%` or an empty
> name returned all stations.

> ⚠️ **Don't rank by `belaqi_overall`.** Only 28 of 123 stations measure all four
> pollutants, and the index only covers what a station measures. An NO₂-only station
> is rated on NO₂ alone, however high the PM. `rank_stations` ranks one pollutant at a time and
> skips stations with under half the best coverage (`src/mcp_server/queries.py:165`).

> ⚠️ **Precipitation is deliberately not served.** `mart_daily_aqi` sums it once per
> pollutant row (`dbt/models/marts/mart_daily_aqi.sql:39`), so it is multiplied by the
> number of pollutants a station measures. Fix the mart before exposing it.

> ⚠️ **The DuckDB version must read the published file.** The server opens the warehouse
> written by the daily refresh, so `duckdb==1.5.3` must match there, in
> `requirements.txt` and in CI. See [[daily-refresh]].

> ⚠️ **`.mcp.json` uses a relative path on purpose.** Claude Code starts the server from
> the project root, and `${CLAUDE_PROJECT_DIR}` is not expanded in `.mcp.json` (checked
> with Claude Code 2.1.323). After changing a tool, start a new session to reload it.