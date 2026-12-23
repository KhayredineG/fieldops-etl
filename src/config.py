"""Environment-driven configuration for the FieldOps ETL pipeline."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_SITES = "tunis:36.8065:10.1815,sfax:34.7406:10.7603,sousse:35.8256:10.6369,gabes:33.8815:10.0982"
HOURLY_VARIABLES = "temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation"


@dataclass(frozen=True)
class Site:
    site_id: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL",
            "postgresql+psycopg2://fieldops:fieldops@localhost:5432/fieldops",
        )
    )
    sites: tuple[Site, ...] = field(default_factory=lambda: parse_sites(os.getenv("SITES", DEFAULT_SITES)))
    lookback_days: int = field(default_factory=lambda: int(os.getenv("LOOKBACK_DAYS", "7")))
    chunk_days: int = field(default_factory=lambda: int(os.getenv("CHUNK_DAYS", "3")))
    api_base: str = field(default_factory=lambda: os.getenv("API_BASE", "https://api.open-meteo.com/v1/forecast"))
    timeout_s: int = field(default_factory=lambda: int(os.getenv("HTTP_TIMEOUT", "20")))
    max_retries: int = field(default_factory=lambda: int(os.getenv("MAX_RETRIES", "4")))
    report_path: Path = field(default_factory=lambda: Path(os.getenv("REPORT_PATH", str(ROOT / "results" / "run_report.json"))))
    schedule_seconds: int = field(default_factory=lambda: int(os.getenv("SCHEDULE_SECONDS", "3600")))

    def date_window(self, start: date | None = None, end: date | None = None) -> tuple[date, date]:
        today = datetime.now(timezone.utc).date()
        return (start or today - timedelta(days=self.lookback_days)), (end or today)


def parse_sites(raw: str) -> tuple[Site, ...]:
    """Parse 'id:lat:lon,id:lat:lon,...' into Site objects."""
    sites = []
    for chunk in raw.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        site_id, lat, lon = chunk.split(":")
        sites.append(Site(site_id.strip(), float(lat), float(lon)))
    if not sites:
        raise ValueError("At least one site must be configured")
    return tuple(sites)
