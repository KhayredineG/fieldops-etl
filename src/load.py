"""Idempotent raw-layer ingestion into PostgreSQL."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Engine, text

UPSERT_SQL = text(
    """
    INSERT INTO raw.site_telemetry (site_id, observed_at, payload, source, ingested_at)
    VALUES (:site_id, :observed_at, CAST(:payload AS jsonb), :source, :ingested_at)
    ON CONFLICT (site_id, observed_at) DO UPDATE
        SET payload = EXCLUDED.payload,
            source = EXCLUDED.source,
            ingested_at = EXCLUDED.ingested_at
    RETURNING (xmax = 0) AS inserted
    """
)


def load_raw(records: list[dict[str, Any]], engine: Engine) -> dict[str, int]:
    """Upsert records and count inserts vs updates (idempotent by primary key)."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    inserted = updated = 0
    with engine.begin() as conn:
        for rec in records:
            result = conn.execute(
                UPSERT_SQL,
                {
                    "site_id": rec["site_id"],
                    "observed_at": rec["observed_at"],
                    "payload": json.dumps(rec["payload"]),
                    "source": rec["source"],
                    "ingested_at": now,
                },
            )
            if result.scalar_one():
                inserted += 1
            else:
                updated += 1
    return {"inserted": inserted, "updated": updated, "total": len(records)}
