"""Data-quality rules applied at ingestion and after transformation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import Engine, text

FIELDS = {
    "temperature_2m": ("temperature_c", -60.0, 60.0),
    "relative_humidity_2m": ("humidity_pct", 0.0, 100.0),
    "wind_speed_10m": ("wind_speed_kmh", 0.0, 200.0),
    "precipitation": ("precipitation_mm", 0.0, 500.0),
}


def valid_measurement(values: dict[str, Any]) -> bool:
    """Return True when every required numeric measurement is present and in range."""
    for key, (_, low, high) in FIELDS.items():
        val = values.get(key)
        if val is None or not isinstance(val, (int, float)):
            return False
        if not (low <= float(val) <= high):
            return False
    return True


class QualityCheckError(RuntimeError):
    pass


def run_quality_checks(engine: Engine, max_age_hours: int = 48) -> list[dict[str, Any]]:
    """Execute post-load SQL quality checks; raise if any fail."""
    checks: list[dict[str, Any]] = []

    def check(name: str, query: str, expected: Any = 0) -> None:
        with engine.connect() as conn:
            actual = conn.execute(text(query)).scalar()
        passed = actual == expected
        checks.append({"name": name, "passed": passed, "actual": actual, "expected": expected})

    check("raw_no_null_keys", "SELECT count(*) FROM raw.site_telemetry WHERE site_id IS NULL OR observed_at IS NULL OR payload IS NULL")
    check("raw_unique_key", """
        SELECT count(*) FROM (
            SELECT site_id, observed_at FROM raw.site_telemetry
            GROUP BY site_id, observed_at HAVING count(*) > 1
        ) t
    """)
    check("stg_invalid_ranges", """
        SELECT count(*) FROM stg.stg_hourly_telemetry
        WHERE temperature_c NOT BETWEEN -60 AND 60
           OR humidity_pct NOT BETWEEN 0 AND 100
           OR wind_speed_kmh < 0 OR wind_speed_kmh > 200
           OR precipitation_mm < 0 OR precipitation_mm > 500
    """)

    with engine.connect() as conn:
        newest = conn.execute(text("SELECT max(observed_at) FROM stg.stg_hourly_telemetry")).scalar()
    fresh = newest is not None and (datetime.now(timezone.utc).replace(tzinfo=None) - newest) <= timedelta(hours=max_age_hours)
    checks.append({"name": "stg_freshness", "passed": fresh, "actual": str(newest), "expected": f"within {max_age_hours}h"})

    check("mart_no_null_metrics", "SELECT count(*) FROM mart.mart_daily_site_metrics WHERE hourly_records IS NULL OR avg_temperature_c IS NULL")
    check("mart_aggregation_matches_stg", """
        SELECT CASE WHEN sum(hourly_records) = (SELECT count(*) FROM stg.stg_hourly_telemetry) THEN 0 ELSE 1 END
        FROM mart.mart_daily_site_metrics
    """)

    failed = [c["name"] for c in checks if not c["passed"]]
    if failed:
        raise QualityCheckError(f"Quality checks failed: {', '.join(failed)}")
    return checks
