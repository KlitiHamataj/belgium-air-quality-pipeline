# Work log

Append-only. Newest entries at the bottom.

---

## [2026-11-11] setup | docs/ wiki scaffolded

- Categories: concepts - architecture - subsystems - decisions - reference - operations - history
- Baseline commit: `9b87f25`
- Created: `docs/{CLAUDE,index,log}.md`, `raw/`, 4 `.claude/commands/docs-*`,
  and `.claude/scripts/docs-lint.py`

- Started in grow mode. First page: `operations/daily-refresh.md`, written from
  `.github/workflows/daily-refresh.yml`, `src/dashboard/app.py` and the ingestion
  filename change made in the same session. No other areas documented yet.

## [2026-11-13] grow | Metabase page

- Added `operations/metabase.md` for the new optional local Metabase (compose profile
  `metabase`, `docker/Dockerfile.metabase`, `src/bi/snapshot.py`, DAG task
  `publish_metabase_snapshot`)
- Linked from `index.md`; added a row to the "When you change code" table in `CLAUDE.md`

## [2026-12-07] fix | station rename broke dbt tests for 20 days

- IRCELINE renamed 4 airport stations ~2026-11-17; `unique` test on
  `mart_station_summary.station_id` failed every run until today.
- `stg_irceline` now uses the latest label/coordinates per station; raw archive is saved
  before checks. Updated [[daily-refresh]] (flow + two new traps).

## [2026-12-12] grow | MCP server page

- Added `subsystems/mcp-server.md` for the new MCP server (`src/mcp_server/`, `.mcp.json`)
- Linked from `index.md`; added a row to the "When you change code" table in `CLAUDE.md`

## [2026-12-12] sync | daily-refresh and metabase verified at cdb8f3a4

- Baseline ff61ab4 (daily-refresh) and fe00500 (metabase); 19 code files changed since.
- [[daily-refresh]]: body already matched the station-rename and raw-upload changes
  (rewritten 2026-12-07 without moving `verified_at`); every `file:line` re-checked. DuckDB
  trap now names CI and the MCP server and links [[mcp-server]] and [[metabase]];
  `.github/workflows/ci.yml` added to sources.
- [[metabase]]: no cited source changed since fe00500. Re-read every claim against the
  current files (driver version, base image, compose profile and mounts, DAG order,
  snapshot swap); all hold, so only `verified_at` moved.
- [[mcp-server]]: `verified_at` set to cdb8f3a4, the CI pin fix it describes; file names
  in "How it fits" written as full paths.
- Unclassified: `README.md`, `.gitignore`, `src/bi/__init__.py`. No new page proposed.

## [2026-12-12] sync | mcp-server after the BelAQI fix

- 98164157 rewrote the BelAQI scale (`dbt/models/marts/mart_daily_aqi.sql`,
  `int_belaqi_scale`) and added a line to the `get_station_daily` docstring.
- [[mcp-server]]: citation moved to `src/mcp_server/server.py:99`; the "Don't rank by
  `belaqi_overall`" trap no longer quotes a label from the old scale. Other citations re-checked.
- Unclassified: the dbt marts, macro and tests have no page yet.
