"""Apply SQL models (staging + mart views) in dependency order."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy import Engine, text

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"


def apply_models(engine: Engine) -> dict[str, int]:
    """Execute SQL model files and return row counts for stg and mart."""
    for name in ("stg_hourly_telemetry.sql", "mart_daily_site_metrics.sql"):
        sql = (MODELS_DIR / name).read_text(encoding="utf-8")
        with engine.begin() as conn:
            conn.execute(text(sql))
    with engine.connect() as conn:
        stg_rows = conn.execute(text("SELECT count(*) FROM stg.stg_hourly_telemetry")).scalar_one()
        mart_rows = conn.execute(text("SELECT count(*) FROM mart.mart_daily_site_metrics")).scalar_one()
    return {"stg_hourly_rows": int(stg_rows), "mart_daily_rows": int(mart_rows)}


def preview_mart(engine: Engine, limit: int = 5) -> list[dict[str, Any]]:
    with engine.connect() as conn:
        rows = conn.execute(
            text(f"SELECT * FROM mart.mart_daily_site_metrics ORDER BY obs_date DESC, site_id LIMIT {int(limit)}")
        ).mappings().all()
    return [dict(r) for r in rows]
