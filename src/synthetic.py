"""Deterministic synthetic telemetry source for offline CI and tests."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

from .config import Settings


def chunk_windows(start: date, end: date, chunk_days: int) -> list[tuple[date, date]]:
    """Split [start, end] into inclusive chunks of at most chunk_days."""
    if end < start:
        raise ValueError("end date must be >= start date")
    if chunk_days < 1:
        raise ValueError("chunk_days must be >= 1")
    windows = []
    current = start
    while current <= end:
        stop = min(current + timedelta(days=chunk_days - 1), end)
        windows.append((current, stop))
        current = stop + timedelta(days=1)
    return windows


def synthetic_response(settings: Settings, start: date, end: date) -> list[dict[str, Any]]:
    """Generate an Open-Meteo-shaped response with deterministic hourly values."""
    days = (end - start).days + 1
    hours = days * 24
    origin = datetime.combine(start, time.min)
    result = []
    for site_idx, site in enumerate(settings.sites):
        times = [
            (origin + timedelta(hours=h)).strftime("%Y-%m-%dT%H:00")
            for h in range(hours)
        ]
        result.append(
            {
                "latitude": site.latitude,
                "longitude": site.longitude,
                "hourly": {
                    "time": times,
                    "temperature_2m": [18 + 6 * site_idx + 5 * ((h % 24) - 12) / 12 for h in range(hours)],
                    "relative_humidity_2m": [50 + 10 * ((h % 24) / 24) + site_idx * 3 for h in range(hours)],
                    "wind_speed_10m": [3 + (h % 7) * 0.5 + site_idx for h in range(hours)],
                    "precipitation": [0.2 if h % 19 == 0 else 0.0 for h in range(hours)],
                },
            }
        )
    return result
