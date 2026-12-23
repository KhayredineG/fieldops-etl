"""Unit tests + optional PostgreSQL integration test for FieldOps ETL."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import pytest

from src.config import Settings, parse_sites
from src.extract import extract_all, normalize_response
from src.quality import valid_measurement
from src.synthetic import chunk_windows, synthetic_response


def test_parse_sites():
    sites = parse_sites("tunis:36.8:10.1,sfax:34.7:10.7")
    assert [s.site_id for s in sites] == ["tunis", "sfax"]
    assert sites[0].latitude == pytest.approx(36.8)


def test_chunk_windows():
    assert chunk_windows(date(2026, 1, 1), date(2026, 1, 7), 3) == [
        (date(2026, 1, 1), date(2026, 1, 3)),
        (date(2026, 1, 4), date(2026, 1, 6)),
        (date(2026, 1, 7), date(2026, 1, 7)),
    ]


def test_valid_measurement():
    good = {"temperature_2m": 22.5, "relative_humidity_2m": 60, "wind_speed_10m": 4.2, "precipitation": 0.0}
    assert valid_measurement(good)
    assert not valid_measurement({**good, "temperature_2m": None})
    assert not valid_measurement({**good, "relative_humidity_2m": 101})
    assert not valid_measurement({**good, "wind_speed_10m": -1})


def test_normalize_response_drops_invalid_rows():
    settings = Settings(sites=parse_sites("tunis:36.8:10.1"))
    raw = synthetic_response(settings, date(2026, 1, 1), date(2026, 1, 1))
    raw[0]["hourly"]["temperature_2m"][0] = None
    records, rejected = normalize_response(raw, ["tunis"], "synthetic")
    assert len(records) == 23
    assert rejected == 1
    assert records[0]["payload"]["temperature_2m"] is not None


def test_extract_all_synthetic():
    settings = Settings(sites=parse_sites("tunis:36.8:10.1,sfax:34.7:10.7"), chunk_days=2)
    result = extract_all(settings, date(2026, 1, 1), date(2026, 1, 3), source="synthetic")
    assert len(result["records"]) == 3 * 24 * 2
    assert result["rejected"] == 0
    assert len(result["windows"]) == 2


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="requires TEST_DATABASE_URL (PostgreSQL)")
def test_pipeline_idempotent(tmp_path: Path):
    from src.config import Settings as S
    from src.run import run_pipeline

    settings = S(
        database_url=os.environ["TEST_DATABASE_URL"],
        sites=parse_sites("tunis:36.8:10.1,sfax:34.7:10.7"),
        lookback_days=7,
        chunk_days=3,
    )
    report_path = tmp_path / "report.json"
    first = run_pipeline(settings=settings, source="synthetic", output=report_path)
    second = run_pipeline(settings=settings, source="synthetic", output=report_path)

    assert first["quality_passed"] and second["quality_passed"]
    assert first["rows_inserted"] == first["rows_extracted"] > 0
    assert second["rows_inserted"] == 0
    assert second["rows_updated"] == second["rows_extracted"]
    assert first["stg_hourly_rows"] == second["stg_hourly_rows"]
    assert first["mart_daily_rows"] == second["mart_daily_rows"]
    assert report_path.exists()
