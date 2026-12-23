"""HTTP extraction from Open-Meteo with chunking, retries and rate-limit handling."""

from __future__ import annotations

import time
from datetime import date, datetime, timezone
from typing import Any

import requests

from .config import HOURLY_VARIABLES, Settings
from .quality import valid_measurement
from .synthetic import chunk_windows, synthetic_response


class ExtractionError(RuntimeError):
    pass


def normalize_response(
    response: list[dict[str, Any]],
    site_ids: list[str],
    source: str,
) -> tuple[list[dict[str, Any]], int]:
    """Convert Open-Meteo response(s) into raw records; return (records, rejected)."""
    records: list[dict[str, Any]] = []
    rejected = 0
    if len(response) != len(site_ids):
        raise ExtractionError(f"Expected {len(site_ids)} site payloads, got {len(response)}")

    for site_id, block in zip(site_ids, response):
        hourly = block.get("hourly", {})
        times = hourly.get("time", [])
        series = {key: hourly.get(key, []) for key in (
            "temperature_2m", "relative_humidity_2m", "wind_speed_10m", "precipitation"
        )}
        for i, stamp in enumerate(times):
            values = {key: series[key][i] if i < len(series[key]) else None for key in series}
            if not valid_measurement(values):
                rejected += 1
                continue
            observed_at = datetime.strptime(stamp, "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc).replace(tzinfo=None)
            records.append(
                {
                    "site_id": site_id,
                    "observed_at": observed_at,
                    "payload": values,
                    "source": source,
                }
            )
    return records, rejected


def fetch_window(settings: Settings, start: date, end: date, session: requests.Session | None = None) -> list[dict[str, Any]]:
    """Fetch one date window for all configured sites with retry/backoff."""
    params = {
        "latitude": ",".join(str(s.latitude) for s in settings.sites),
        "longitude": ",".join(str(s.longitude) for s in settings.sites),
        "hourly": HOURLY_VARIABLES,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "timezone": "UTC",
    }
    own_session = session is None
    sess = session or requests.Session()
    try:
        for attempt in range(1, settings.max_retries + 1):
            try:
                resp = sess.get(settings.api_base, params=params, timeout=settings.timeout_s)
                if resp.status_code == 429:
                    wait = float(resp.headers.get("Retry-After", min(2 ** attempt, 16)))
                    time.sleep(min(wait, 30))
                    continue
                resp.raise_for_status()
                data = resp.json()
                return data if isinstance(data, list) else [data]
            except (requests.RequestException, ValueError) as exc:
                if attempt == settings.max_retries:
                    raise ExtractionError(f"Failed {start}..{end} after {attempt} attempts: {exc}") from exc
                time.sleep(min(2 ** attempt, 16))
        raise ExtractionError(f"Rate limited on {start}..{end} after {settings.max_retries} attempts")
    finally:
        if own_session:
            sess.close()


def extract_all(settings: Settings, start: date, end: date, source: str = "api") -> dict[str, Any]:
    """Extract all windows; returns records, rejected count and window metadata."""
    windows = chunk_windows(start, end, settings.chunk_days)
    site_ids = [s.site_id for s in settings.sites]
    all_records: list[dict[str, Any]] = []
    rejected = 0
    for w_start, w_end in windows:
        if source == "synthetic":
            raw = synthetic_response(settings, w_start, w_end)
        else:
            raw = fetch_window(settings, w_start, w_end)
        records, bad = normalize_response(raw, site_ids, source)
        all_records.extend(records)
        rejected += bad
    return {
        "records": all_records,
        "rejected": rejected,
        "windows": [{"start": a.isoformat(), "end": b.isoformat()} for a, b in windows],
        "site_ids": site_ids,
        "source": source,
    }
