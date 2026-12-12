# Belgium Air Quality Pipeline

**[Live Dashboard](https://belgium-air-quality-pipeline.streamlit.app/)**

End-to-end ELT pipeline ingesting hourly air quality data from Belgium's official monitoring network, transforming it with dbt, validating with Great Expectations, and serving it through a FastAPI endpoint and Streamlit geospatial dashboard.


## Screenshots

![Dashboard Map](docs/dashboard-map.png)

![Station Detail](docs/dashboard-charts.png)

![Airflow DAG](docs/airflow-dag.png)

## dbt Lineage

![dbt Lineage](docs/dbt-lineage.png)

## Architecture

```
IRCELINE SOS API ──┐
├──▶ Python Ingestion ──▶ Raw Parquet ──▶ dbt (DuckDB) ──▶ FastAPI / Streamlit
Open-Meteo API ────┘     (Airflow)            (local)       staging →          (serving layer)
intermediate →
marts
```

## What It Does

- **Ingests** hourly PM2.5, PM10, NO₂, and O₃ readings from 120+ Belgian monitoring stations via the IRCELINE SOS API
- **Enriches** pollution data with weather conditions (temperature, wind speed, boundary layer height) from Open-Meteo
- **Transforms** raw data through a dbt layer: cleaning, deduplication, pollutant name standardization, and weather-station joining
- **Computes** Belgium's BelAQI index (1-10 scale, IRCEL-CELINE's 2022 revision) per station per day
- **Validates** data quality using dbt tests and Great Expectations (null checks, range validation, coordinate bounds, uniqueness)
- **Serves** results through a FastAPI REST API with geospatial queries (find stations within N km of any coordinate)
- **Visualizes** everything in a Streamlit dashboard with an interactive Folium map, Plotly time series, and weather correlation charts
- **Refreshes** the live dashboard daily with a scheduled GitHub Actions workflow (ingest → dbt run → dbt test → Great Expectations → publish). The refreshed warehouse is only published when every check passes
- **Orchestrates** the same pipeline locally with an Airflow DAG in Docker Compose (the local equivalent of the GitHub Actions refresh)
- **Answers questions in plain language** through an MCP server, so AI assistants like Claude can query the latest data: find stations by name or location, read daily history, and rank stations by pollutant

## Tech Stack

| Layer | Tool | Purpose |
|-------|------|---------|
| Ingestion | Python, httpx | Pull from IRCELINE + Open-Meteo APIs |
| Storage | Parquet | Columnar raw storage |
| Transform | dbt (dbt-duckdb) | Staging → intermediate → mart models |
| Warehouse | DuckDB | Analytical queries |
| Data Quality | dbt tests, Great Expectations | Validation gates |
| Orchestration | GitHub Actions (production), Apache Airflow in Docker Compose (local) | Daily refresh of the live dashboard; Airflow DAG is the local equivalent |
| API | FastAPI | REST endpoints with geo queries |
| AI access | MCP Python SDK | Tools that let AI assistants query the marts |
| Dashboard | Streamlit, Folium, Plotly | Interactive visualization |
| BI (optional, local) | Metabase + DuckDB driver | Self-service questions and dashboards on the marts |
| Infrastructure | Docker Compose | Full stack in one command |
| CI/CD | GitHub Actions | Lint + test on every push; daily data refresh published as a release asset |

## Quick Start

```bash
# Clone
git clone https://github.com/KlitiHamataj/belgium-air-quality-pipeline.git
cd belgium-air-quality-pipeline

# Option 1: Run locally
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

python -m src.ingestion.run_all          # Pull data
cd dbt && dbt run --profiles-dir .       # Transform
dbt test --profiles-dir .                # Test
cd ..
python -m src.quality.validate           # Great Expectations
python -m uvicorn src.api.main:app       # API at :8000
streamlit run src/dashboard/app.py       # Dashboard at :8501

# Option 2: Docker (everything at once)
docker compose up --build
# Airflow UI at :8080 (admin/admin)
# API at :8000
# Dashboard at :8501
```

## Metabase (optional, local)

A local Metabase instance for ad-hoc questions and dashboards on the dbt marts.

```bash
python -m src.bi.snapshot                        # snapshot the warehouse for Metabase
docker compose --profile metabase up --build metabase
# Metabase at :3000
```

On first start, create an admin account, then **Add a database**:

| Field | Value |
|-------|-------|
| Database type | DuckDB |
| Display name | Belgium Air Quality |
| Database file | `/warehouse/air_quality.duckdb` |
| Establish a read-only connection | **on** |

The tables appear under `main_marts` (`mart_daily_aqi`, `mart_station_summary`) and `main_intermediate`.

Metabase reads a **snapshot**, not the live warehouse: DuckDB file locks would otherwise make the next `dbt run` fail while Metabase is open. The Airflow DAG republishes the snapshot as its last step, after every check passes. When you run the pipeline by hand, rerun `python -m src.bi.snapshot`. The first image build downloads about 700 MB.

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /health` | Pipeline status and latest data date |
| `GET /stations` | All stations with BelAQI summary stats |
| `GET /stations/{id}/daily` | Daily AQI time series for a station |
| `GET /nearby?lat=50.85&lon=4.35&radius_km=10` | Geospatial query: stations near a point |

## MCP Server

An [MCP](https://modelcontextprotocol.io) server lets AI assistants such as Claude query the data directly. It reads the latest published warehouse, the same one the live dashboard uses, and caches it for an hour.

| Tool | Description |
|------|-------------|
| `get_data_status` | Date range, station count, days since the latest data |
| `find_stations` | Stations by name, ignoring case and accents ("liege", "Gent") |
| `find_nearby_stations` | Stations within N km of a coordinate, closest first |
| `get_station_daily` | Daily BelAQI, pollutants and weather for one station |
| `rank_stations` | Stations ranked by average PM2.5, PM10, NO₂ or O₃ |

**With Claude Code**, the server is registered in `.mcp.json`. Create the `venv` as in Quick Start, start Claude Code in the project folder, and approve `belgium-air-quality` when asked. Check it with `/mcp`.

**Other clients** start it with:

```bash
venv/bin/python -m src.mcp_server.server   # run from the project root; speaks MCP over stdio
```

The BelAQI values follow IRCEL-CELINE's daily index, computed from this pipeline's data: they can differ from IRCEL-CELINE's published values and are not the real-time index.

## dbt Model Lineage

Raw Parquet
└── stg_irceline          (clean, dedupe, standardize pollutant names)
└── stg_weather            (clean, add date/hour columns)
└── int_air_quality_weather   (join AQ with nearest weather station)
└── mart_daily_aqi      (daily BelAQI per station)
└── mart_station_summary  (aggregate stats per station)

## BelAQI Index

The pipeline computes Belgium's BelAQI daily index as revised by [IRCEL-CELINE](https://www.irceline.be/en/air-quality/measurements/belaqi-2022/info_nov2022) in November 2022, based on the WHO 2021 guidelines. Each pollutant gets a sub-index, and the overall index is the worst of them. PM and NO₂ use the daily mean; O₃ uses the daily maximum 8-hour mean. Concentrations in µg/m³:

| Index | Label | PM2.5 | PM10 | NO₂ | O₃ |
|-------|-------|-------|------|-----|----|
| 1 | Excellent | 0–2.5 | 0–5 | 0–5 | 0–30 |
| 2 | Very good | 2.6–5 | 6–15 | 6–10 | 31–60 |
| 3 | Good | 5.1–7.5 | 16–25 | 11–15 | 61–70 |
| 4 | Fairly good | 7.6–10 | 26–35 | 16–20 | 71–80 |
| 5 | Moderate | 11–15 | 36–45 | 21–25 | 81–100 |
| 6 | Poor | 16–25 | 46–60 | 26–30 | 101–130 |
| 7 | Very poor | 26–35 | 61–70 | 31–35 | 131–160 |
| 8 | Bad | 36–40 | 71–80 | 36–40 | 161–190 |
| 9 | Very bad | 41–50 | 81–100 | 41–50 | 191–220 |
| 10 | Horrible | >50 | >100 | >50 | >220 |

The index covers only the pollutants a station measures, so stations measuring fewer pollutants can look cleaner. The thresholds live in `dbt/models/intermediate/int_belaqi_scale.sql`.

> **Correction (December 2026).** Until this fix, the pipeline used thresholds that did not match the official revised index: they were close to the 2017 scale for PM, far too lenient for NO₂, and rated O₃ on its daily average instead of the maximum 8-hour mean. Published values were therefore too optimistic. For example, Bruxelles (Sainte-Catherine) on 9 December 2026 had a daily NO₂ mean of 27.75 µg/m³: the old scale gave 3 (Good), the official index gives 6 (Poor). Every day is recomputed from the raw history on the next refresh, so the dashboard shows corrected values for the whole period, not only from the fix onward.

## Project Structure

```
belgium-air-quality-pipeline/
├── dags/                          # Airflow DAG
│   └── air_quality_dag.py
├── src/
│   ├── ingestion/                 # Data extraction
│   │   ├── irceline.py            # IRCELINE SOS API client
│   │   ├── weather.py             # Open-Meteo API client
│   │   ├── config.py              # Settings from .env
│   │   └── run_all.py             # Manual runner
│   ├── api/                       # FastAPI
│   │   └── main.py
│   ├── mcp_server/                # MCP server for AI assistants
│   │   ├── server.py              # Tool definitions
│   │   ├── queries.py             # SQL behind each tool
│   │   └── warehouse.py           # Download, cache and open the warehouse
│   ├── dashboard/                 # Streamlit
│   │   └── app.py
│   ├── bi/                        # Metabase
│   │   └── snapshot.py            # Read-only warehouse copy
│   └── quality/                   # Great Expectations
│       └── validate.py
├── dbt/
│   ├── models/
│   │   ├── staging/               # Clean + standardize
│   │   ├── intermediate/          # Join AQ + weather
│   │   └── marts/                 # BelAQI + summaries
│   ├── dbt_project.yml
│   └── profiles.yml
├── tests/                         # pytest unit tests
├── docker/
│   ├── Dockerfile
│   ├── Dockerfile.airflow
│   └── Dockerfile.metabase
├── .github/workflows/
│   ├── ci.yml                     # Lint + test on every push
│   └── daily-refresh.yml          # Scheduled daily pipeline run + publish
├── docker-compose.yml
└── requirements.txt
```

## Data Sources

- **[IRCELINE](https://geo.irceline.be/sos)** — Belgium's official interregional air quality monitoring network. CC-BY-4.0 license.
- **[Open-Meteo](https://open-meteo.com/)** — Weather data API. Free, no key required.

## License

MIT
