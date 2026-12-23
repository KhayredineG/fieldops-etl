"""PostgreSQL schema initialization."""

from __future__ import annotations

from sqlalchemy import Engine, create_engine, text


def make_engine(database_url: str) -> Engine:
    return create_engine(database_url, pool_pre_ping=True, future=True)


def init_schema(engine: Engine) -> None:
    """Create schemas and the raw landing table (idempotent)."""
    with engine.begin() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS raw"))
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS stg"))
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS mart"))
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS raw.site_telemetry (
                    site_id     VARCHAR(64)  NOT NULL,
                    observed_at TIMESTAMP    NOT NULL,
                    payload     JSONB        NOT NULL,
                    source      VARCHAR(32)  NOT NULL,
                    ingested_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (site_id, observed_at)
                )
                """
            )
        )
        conn.execute(
            text("CREATE INDEX IF NOT EXISTS idx_site_telemetry_observed_at ON raw.site_telemetry (observed_at)")
        )
