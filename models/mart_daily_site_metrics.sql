-- Mart model: daily aggregated site metrics for downstream analytics/BI.
CREATE OR REPLACE VIEW mart.mart_daily_site_metrics AS
SELECT
    site_id,
    observed_at::date                                AS obs_date,
    count(*)::integer                                AS hourly_records,
    round(avg(temperature_c)::numeric, 2)            AS avg_temperature_c,
    round(min(temperature_c)::numeric, 2)            AS min_temperature_c,
    round(max(temperature_c)::numeric, 2)            AS max_temperature_c,
    round(avg(humidity_pct)::numeric, 2)             AS avg_humidity_pct,
    round(sum(wind_speed_kmh)::numeric, 2)           AS total_wind_kmh,
    round(sum(precipitation_mm)::numeric, 2)         AS total_precipitation_mm
FROM stg.stg_hourly_telemetry
GROUP BY site_id, observed_at::date;
