# FieldOps ETL — Automated Site Telemetry Pipeline

[![CI](https://github.com/KhayredineG/fieldops-etl/actions/workflows/ci.yml/badge.svg)](https://github.com/KhayredineG/fieldops-etl/actions/workflows/ci.yml)
[![Live report](https://img.shields.io/badge/live-pipeline%20report-0a3871)](https://khayredineg.github.io/fieldops-etl/)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB)](requirements.txt)
[![PostgreSQL 16](https://img.shields.io/badge/postgresql-16-336791)](docker-compose.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

An idempotent batch ETL pipeline that ingests hourly site telemetry from the Open-Meteo API into a layered PostgreSQL warehouse (`raw` → `stg` → `mart`), enforces data-quality checks, and emits a measured run report.

**Measured 92-day run (2026-12-23):** 8,928 hourly records across 4 Tunisian sites in **45.8 s**, 6/6 quality checks passed, 372 daily mart rows. A repeat run inserted **0** new rows and updated all 8,928 — proving idempotency.

**[Explore the interactive pipeline report →](https://khayredineg.github.io/fieldops-etl/)**

## Architecture

```mermaid
flowchart LR
    API[Open-Meteo API] -->|chunked windows + retries| E[extract.py]
    SYN[Synthetic source<br/>offline CI] --> E
    E -->|validated records| L[load.py<br/>ON CONFLICT DO UPDATE]
    L --> R[(raw.site_telemetry<br/>JSONB, PK site_id + observed_at)]
    R --> T[transform.py<br/>SQL models]
    T --> S[(stg.stg_hourly_telemetry<br/>typed hourly view)]
    S --> M[(mart.mart_daily_site_metrics<br/>daily aggregates)]
    M --> Q[quality.py<br/>6 checks]
    Q --> REP[results/run_report.json]
```

### Layers & schema

| Layer | Object | Description |
| --- | --- | --- |
| `raw` | `site_telemetry` | Landing table: `site_id`, `observed_at`, `payload JSONB`, `source`, `ingested_at`; composite PK `(site_id, observed_at)` |
| `stg` | `stg_hourly_telemetry` | Flattens JSONB into `temperature_c`, `humidity_pct`, `wind_speed_kmh`, `precipitation_mm` |
| `mart` | `mart_daily_site_metrics` | Daily per-site aggregates: hourly record count, avg/min/max temperature, avg humidity, total wind & precipitation |

SQL definitions live in [`models/`](models/) and are applied in dependency order by `src/transform.py`.

## What it does

- **Chunked extraction** (`src/extract.py`): splits the date range into configurable windows (`CHUNK_DAYS`), batches all sites in one request, retries with exponential backoff, honours HTTP 429 `Retry-After`, and rejects invalid/null measurements.
- **Idempotent loading** (`src/load.py`): `INSERT ... ON CONFLICT (site_id, observed_at) DO UPDATE ... RETURNING (xmax = 0)` counts real inserts vs updates in one query.
- **Data quality** (`src/quality.py`): ingestion-time range validation plus 6 post-load SQL checks — no null keys, unique key, valid measurement ranges, 48h freshness, no null mart metrics, and mart/stg aggregation consistency. Fails the run if any check does not pass.
- **Scheduled batch** (`src/scheduler.py`): APScheduler hourly loop, also available via `docker compose --profile schedule up`.
- **Interactive report** (`scripts/build_report.py`): generates `docs/index.html` from committed artifacts only, with no live DB or API keys required.

## Measured results

Committed in [`results/run_report.json`](results/run_report.json) from two real Docker Compose + live API executions:

| Metric | First run | Second run (idempotency) |
| --- | ---: | ---: |
| Duration | 45.836 s | 68.907 s |
| Rows extracted | 8,928 | 8,928 |
| Rows rejected | 0 | 0 |
| Rows inserted | **8,928** | **0** |
| Rows updated | 0 | **8,928** |
| `stg_hourly_rows` | 8,928 | 8,928 |
| `mart_daily_rows` | 372 | 372 |
| Quality checks passed | 6/6 | 6/6 |

Window: 2026-09-22 → 2026-12-23 (92 days, 31 chunks) · Sites: `tunis`, `sfax`, `sousse`, `gabes` · Source: Open-Meteo API.

## Quick start (Docker Compose)

```bash
docker compose up --build --abort-on-container-exit
```

This starts `postgres:16-alpine`, waits for `pg_isready`, builds and runs the `etl` batch container, and writes `/app/results/run_report.json` into the `reports` volume. To inspect the report:

```bash
docker compose run --rm etl
# Reproduce the 92-day measured window:
LOOKBACK_DAYS=92 docker compose run --rm etl
# Copy the report out of the volume:
docker compose cp etl:/app/results/run_report.json ./run_report.json
```

Run the scheduler loop instead:

```bash
docker compose --profile schedule up
```

### Run locally without Docker

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
python -m src.run --output results/run_report.json
# Offline / deterministic source (no external API):
python -m src.run --source synthetic --output results/run_report.json
# Regenerate the interactive report:
python scripts/build_report.py
```

Configuration is via environment variables — see [`.env.example`](.env.example) (`DATABASE_URL`, `SITES`, `LOOKBACK_DAYS`, `CHUNK_DAYS`, `MAX_RETRIES`, `SCHEDULE_SECONDS`).

## Tests & CI

```bash
pytest -q                                     # unit tests
TEST_DATABASE_URL=postgresql+psycopg2://... pytest -q   # + PostgreSQL idempotency test
```

GitHub Actions spins up a `postgres:16-alpine` service, runs `pytest -q` (including the idempotency integration test), executes an end-to-end synthetic batch, and rebuilds `docs/index.html` on every push — see [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

## Stack

Python 3.12+ · PostgreSQL 16 · SQLAlchemy 2 · psycopg2 · Docker Compose · APScheduler · requests · Plotly · pytest · GitHub Pages

## Project layout

```
scripts/build_report.py         # Builds docs/index.html from committed artifacts
scripts/*.py                    # Extract, load, transform, quality, run, scheduler, synthetic
models/                         # stg + mart SQL views
tests/test_pipeline.py          # Unit + PostgreSQL idempotency integration tests
results/run_report.json         # Committed measured two-run report
results/mart_preview.csv        # Derived daily mart rows powering the report
docs/index.html                 # GitHub Pages interactive pipeline report
docker-compose.yml / Dockerfile # Postgres 16 + batch etl + scheduler profile
```

## Limitations

- Targets PostgreSQL specifically (`JSONB`, `xmax` insert detection); no SQLite fallback.
- The Open-Meteo forecast API provides up to 92 days of history, so `LOOKBACK_DAYS` is capped by the provider; an archive endpoint would be needed for multi-year history.
- The public weather API is keyless and rate-limited, so a deterministic synthetic source exists for reproducible offline CI.

## Attribution

Weather observations from [Open-Meteo](https://open-meteo.com/) (CC BY 4.0). Only derived aggregates and metrics are published — no raw dataset or live database endpoint. MIT licensed — see [LICENSE](LICENSE).
