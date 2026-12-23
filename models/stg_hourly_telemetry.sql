-- Staging model: flatten raw JSONB telemetry into typed hourly columns.
CREATE OR REPLACE VIEW stg.stg_hourly_telemetry AS
SELECT
    site_id,
    observed_at,
    (payload->>'temperature_2m')::double precision       AS temperature_c,
    (payload->>'relative_humidity_2m')::double precision AS humidity_pct,
    (payload->>'wind_speed_10m')::double precision       AS wind_speed_kmh,
    (payload->>'precipitation')::double precision        AS precipitation_mm,
    source,
    ingested_at
FROM raw.site_telemetry;
