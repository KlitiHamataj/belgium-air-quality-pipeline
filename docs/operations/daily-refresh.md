---
title: Daily refresh and data publishing
type: operation
created: 2026-11-11
updated: 2026-12-12
sources:
  - code: .github/workflows/daily-refresh.yml
  - code: src/dashboard/app.py
  - code: src/ingestion/irceline.py
  - code: src/ingestion/weather.py
  - code: dbt/models/staging/stg_irceline.sql
  - code: requirements.txt
  - code: .github/workflows/ci.yml
verified_at: cdb8f3a4
---

# Daily refresh and data publishing

The live Streamlit dashboard is kept fresh by a scheduled GitHub Actions workflow, not by
Airflow. The Airflow DAG in Docker Compose (`dags/air_quality_dag.py`) runs the same
steps locally.

## Flow

The workflow runs daily at 06:17 UTC (`.github/workflows/daily-refresh.yml:9`), with a
manual "Run workflow" button that takes a `lookback_hours` input (default 30, use 168
for a 7-day backfill). One job, steps in order:

1. Restore the raw Parquet history from the `raw-data.tar.gz` asset on the `data-latest`
   release (`.github/workflows/daily-refresh.yml:51`)
2. Ingest IRCELINE + Open-Meteo (`src/ingestion/run_all.py`), exits 1 if either fails
3. Upload the raw archive to the `data-latest` pre-release, creating it if missing
   (`.github/workflows/daily-refresh.yml:75`). This happens before any check
4. `dbt run` on a freshly deleted warehouse file
   (`.github/workflows/daily-refresh.yml:87`), then `dbt test`
5. Great Expectations (`src/quality/validate.py`)
6. Write the date range to the run's step summary
7. Upload `air_quality.duckdb` with `--clobber`
   (`.github/workflows/daily-refresh.yml:112`)

Any failing check stops the job before step 7, so the dashboard keeps the last good
warehouse, while that day's raw data is already saved.

The dashboard downloads the release asset (`src/dashboard/app.py:31`), caches the
connection for an hour (`src/dashboard/app.py:70`) and falls back to the warehouse file
committed on `main` (stale, May 2026) if the download fails
(`src/dashboard/app.py:119` shows a caption when that happens). "Data up to" under the
header is `max(measurement_date)` from `mart_daily_aqi`.

Why a release asset and not commits: a binary committed daily grows git history forever
and triggers CI plus a Streamlit redeploy each day. A rolling release asset is replaced in
place and has a stable URL.

## Traps

> ⚠️ History lives only in the raw Parquet archive, not in the warehouse. dbt rebuilds
> every table from `data/raw/*.parquet` (`dbt/models/staging/stg_irceline.sql:10`), and a
> GitHub runner starts empty. Losing or overwriting `raw-data.tar.gz` loses all history,
> even though the old `.duckdb` looked complete.

> ⚠️ The restore step must fail on any error other than "release not found"
> (`.github/workflows/daily-refresh.yml:55`). Treating a network error as "no history"
> would publish a one-day archive over the full one.

> ⚠️ Raw file names carry a time suffix (`src/ingestion/irceline.py:193`,
> `src/ingestion/weather.py:157`). With date-only names, a second run on the same day
> overwrote the first, so a short re-run after a 7-day backfill would drop six days.

> ⚠️ DuckDB is pinned to the same version everywhere the published file is written or
> read: the workflow that writes it (`.github/workflows/daily-refresh.yml:49`),
> `requirements.txt:10` (Streamlit Cloud and the [[mcp-server]], which both open the
> release asset), CI (`.github/workflows/ci.yml:24`), and the Metabase driver
> ([[metabase]]). A file written by a newer DuckDB may not open in an older one; bump them
> all together.

> ⚠️ Keep the raw upload before the checks (`.github/workflows/daily-refresh.yml:75`).
> Until 2026-12-07 it sat in the final publish step, so from 17 Nov to 6 Dec every failed
> run threw its raw data away and 19 days had to be backfilled with a 528h manual run.

> ⚠️ IRCELINE changes station attributes without changing the ID: on ~2026-11-17 four
> airport stations (1752, 1753, 1766, 1767) gained a city in their label. Marts group by
> label and coordinates, so the old and new names made two rows per station and failed the
> `unique` test on `mart_station_summary.station_id` for 20 days.
> `dbt/models/staging/stg_irceline.sql:61` now takes the latest label and coordinates per
> station for every row; do not group by raw station attributes downstream.

> ⚠️ Keep the cron off minute 0. GitHub delays or drops scheduled runs at the top of the
> hour under load; the original `0 6 * * *` never fired on its first day. A schedule is
> registered by a push that changes the workflow file, so after a force-push of that
> commit, push a fresh change to the file if scheduled runs stop appearing.

> ⚠️ GitHub disables scheduled workflows in a public repo after 60 days without commits.
> It emails first; re-enable from the Actions tab.

> ⚠️ `gh release create` tags the commit at the tip of `main`. If `main` is ever rewritten,
> move the `data-latest` tag too, or the old commit stays reachable through it.

## Operating it

- Run on demand: Actions tab, "Daily refresh", "Run workflow", or
  `gh workflow run daily-refresh.yml -f lookback_hours=168`. Both APIs served a 528h
  (22-day) range on 2026-12-07
- When runs fail: `gh run view <id> --log-failed` shows the failing step; reproduce
  locally on a scratch copy with the downloaded `raw-data.tar.gz` before changing models
- Check what is live: `gh release view data-latest`; the run page's summary shows the date
  range that was published
- Starting history over: delete the `raw-data.tar.gz` asset; the next run starts empty
